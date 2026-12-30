param(
  [string]$QaDbName = '',
  [int]$Port = 18080,
  [switch]$SkipProvisionFresh,
  [switch]$SkipLegacyUpgrade,
  [switch]$AllowResetExisting,
  [switch]$KeepDb
)

$ErrorActionPreference = 'Stop'

$createdEphemeralDb = $false
if ([string]::IsNullOrWhiteSpace($QaDbName)) {
  if ($SkipProvisionFresh) {
    throw 'Refused: -SkipProvisionFresh requires an explicit -QaDbName ending with _qa or _test.'
  }
  $shortSuffix = [guid]::NewGuid().ToString('N').Substring(0, 8)
  $QaDbName = "ifbbpro_qa_${shortSuffix}_qa"
  $createdEphemeralDb = $true
} elseif ($QaDbName -eq 'ifbbpro_center' -or (-not ($QaDbName.EndsWith('_qa') -or $QaDbName.EndsWith('_test')))) {
  throw "Refused: QaDbName must end with '_qa' or '_test' (never 'ifbbpro_center')."
}

$backendRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$venvPython = Join-Path $backendRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPython)) {
  throw @"
Missing standalone virtual environment at '$venvPython'.
Create and install dependencies first:
  python -m venv backend-py\.venv
  .\backend-py\.venv\Scripts\python.exe -m pip install -r backend-py\requirements.txt
"@
}

& $venvPython -c "import fastapi, uvicorn, pymysql, argon2, bcrypt, httpx, zoneinfo" 2>$null
if ($LASTEXITCODE -ne 0) {
  throw "Python interpreter '$venvPython' is missing required backend dependencies. Run pip install -r backend-py\requirements.txt."
}

function Test-TcpPortOpen {
  param([string]$TargetHost, [int]$TargetPort)
  $client = New-Object System.Net.Sockets.TcpClient
  try {
    $asyncResult = $client.BeginConnect($TargetHost, $TargetPort, $null, $null)
    $connected = $asyncResult.AsyncWaitHandle.WaitOne(250, $false)
    if ($connected -and $client.Connected) {
      $client.EndConnect($asyncResult)
      return $true
    }
    return $false
  } catch {
    return $false
  } finally {
    $client.Close()
  }
}

if (Test-TcpPortOpen -TargetHost '127.0.0.1' -TargetPort $Port) {
  throw "Refused: Port $Port on 127.0.0.1 is already in use by another process. Stop it or pass -Port <free_port>."
}

if (-not $SkipProvisionFresh) {
  Write-Output "`n--- Provisioning fresh QA DB '$QaDbName' ---"
  $provArgs = @(
    (Join-Path $PSScriptRoot 'provision_qa_db.py'),
    '--mode', 'fresh',
    '--db', $QaDbName
  )
  if ($AllowResetExisting) {
    $provArgs += '--allow-reset'
  }
  & $venvPython @provArgs
  if ($LASTEXITCODE -ne 0) {
    throw "Failed to provision fresh QA database '$QaDbName'."
  }
}

$prevAppEnv = $env:IFBBPRO_APP_ENV
$prevDb = $env:IFBBPRO_DB_NAME
$prevApi = $env:IFBBPRO_TEST_API_BASE
$prevRunId = $env:IFBBPRO_QA_RUN_ID
$serverProc = $null

$qaRunId = [guid]::NewGuid().ToString()
$results = @()

try {
  $env:IFBBPRO_APP_ENV = 'test'
  $env:IFBBPRO_DB_NAME = $QaDbName
  $env:IFBBPRO_TEST_API_BASE = "http://127.0.0.1:$Port"
  $env:IFBBPRO_QA_RUN_ID = $qaRunId

  $serverProc = Start-Process -FilePath $venvPython `
    -ArgumentList '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$Port", '--log-level', 'warning' `
    -WorkingDirectory $backendRoot `
    -WindowStyle Hidden `
    -PassThru

  $healthy = $false
  for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 250
    if ($serverProc.HasExited) {
      throw "Isolated QA Uvicorn process exited early with code $($serverProc.ExitCode)."
    }
    try {
      $resp = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2
      if ($resp.StatusCode -eq 200) {
        $json = $resp.Content | ConvertFrom-Json
        if (
          $json.success -eq $true -and
          $json.data.database -eq 'connected' -and
          $json.data.qaRunId -eq $qaRunId -and
          $json.data.databaseName -eq $QaDbName
        ) {
          $healthy = $true
          break
        } else {
          throw "Handshake mismatch on http://127.0.0.1:$Port/health: expected qaRunId='$qaRunId', databaseName='$QaDbName', got '$($resp.Content)'"
        }
      }
    } catch {
      if ($_.Exception.Message -like 'Handshake mismatch*') {
        throw
      }
    }
  }

  if (-not $healthy) {
    throw "Isolated QA Python server on port $Port did not pass health/DB handshake."
  }

  Write-Output "[QA] Verified FastAPI handshake: port=$Port, db=$QaDbName, qaRunId=$qaRunId"

  $testScripts = @(
    (Join-Path $PSScriptRoot 'test_auth03_backend.py'),
    (Join-Path $PSScriptRoot 'test_sprint0_phase2_qa.py'),
    (Join-Path $PSScriptRoot 'test_sprint0_phase3_tuition_qa.py'),
    (Join-Path $PSScriptRoot 'test_hp02_discounts_qa.py'),
    (Join-Path $PSScriptRoot 'test_hp04_payment_voids_qa.py'),
    (Join-Path $PSScriptRoot 'test_auth05_profiles_and_enrollment_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh01_facilities_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh02_calendar_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh03_generation_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh04_conflicts_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh04_rules_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh05_adjustments_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh06_timetable_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh07_approval_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh08_affected_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh10_timesheets_qa.py'),
    (Join-Path $PSScriptRoot 'test_admin01_applications_qa.py'),
    (Join-Path $PSScriptRoot 'test_admin02_cv_extractor_qa.py'),
    (Join-Path $PSScriptRoot 'test_foundation_step02_qa.py'),
    (Join-Path $PSScriptRoot 'test_hs05_student_360_qa.py'),
    (Join-Path $PSScriptRoot 'test_hs06_students_excel_qa.py'),
    (Join-Path $PSScriptRoot 'test_kq02_session_logs_qa.py'),
    (Join-Path $PSScriptRoot 'test_kq03_attendance_alerts_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh09_teacher_leaves_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh12_teacher_timesheets_qa.py'),
    (Join-Path $PSScriptRoot 'test_ts01_placement_tests_qa.py'),
    (Join-Path $PSScriptRoot 'test_ts03_waitlist_qa.py'),
    (Join-Path $PSScriptRoot 'test_ts05_class_transfers_qa.py'),
    (Join-Path $PSScriptRoot 'test_ts07_reserves_t16_qa.py'),
    (Join-Path $PSScriptRoot 'test_cc01_certificates_qa.py'),
    (Join-Path $PSScriptRoot 'test_qt02_enrollment_reports_qa.py'),
    (Join-Path $PSScriptRoot 'test_qt03_learning_teaching_reports_qa.py'),
    (Join-Path $PSScriptRoot 'test_qt05_report_exports_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh13_term_optimizer_qa.py'),
    (Join-Path $PSScriptRoot 'test_lh14_ai_coordinator_qa.py'),
    (Join-Path $PSScriptRoot 'test_nt01_staff_teacher_uat_qa.py'),
    (Join-Path $PSScriptRoot 'test_nt02_student_admin_uat_qa.py'),
    (Join-Path $PSScriptRoot 'test_tk01_performance_benchmark_qa.py'),
    (Join-Path $PSScriptRoot 'test_tk03_opening_data_qa.py'),
    (Join-Path $PSScriptRoot 'test_bg02_training_walkthrough_qa.py'),
    (Join-Path $PSScriptRoot 'test_bg04_handover_gate_qa.py'),
    (Join-Path $PSScriptRoot 'test_endpoints_smoke.py')
  )
  if (-not $SkipLegacyUpgrade) {
    $testScripts += (Join-Path $PSScriptRoot 'test_legacy_migration_qa.py')
  }

  foreach ($testScript in $testScripts) {
    $leaf = Split-Path -Leaf $testScript
    Write-Output "`n--- Running $leaf ---"
    & $venvPython $testScript
    $exitCode = $LASTEXITCODE
    $results += [PSCustomObject]@{
      Suite    = $leaf
      ExitCode = $exitCode
      Status   = if ($exitCode -eq 0) { 'PASS' } else { 'FAIL' }
    }
  }

  Write-Output "`n=== QA Suite Summary ==="
  $results | Format-Table -AutoSize
  $failedSuites = @($results | Where-Object { $_.ExitCode -ne 0 })
  if ($failedSuites.Count -gt 0) {
    throw "QA suite failed: $($failedSuites.Suite -join ', ')"
  }
} finally {
  if ($serverProc -and -not $serverProc.HasExited) {
    Stop-Process -Id $serverProc.Id -Force -ErrorAction SilentlyContinue
  }
  if ($createdEphemeralDb -and (-not $KeepDb)) {
    & $venvPython (Join-Path $PSScriptRoot 'provision_qa_db.py') --mode drop --db $QaDbName --allow-reset
  }
  $env:IFBBPRO_APP_ENV = $prevAppEnv
  $env:IFBBPRO_DB_NAME = $prevDb
  $env:IFBBPRO_TEST_API_BASE = $prevApi
  $env:IFBBPRO_QA_RUN_ID = $prevRunId
}
