param(
  [string]$QaDbName = 'ifbbpro_center_qa',
  [int]$Port = 18080
)

$ErrorActionPreference = 'Stop'

if ($QaDbName -eq 'ifbbpro_center' -or (-not ($QaDbName.EndsWith('_qa') -or $QaDbName.EndsWith('_test')))) {
  throw "Refused: QaDbName must end with '_qa' or '_test' (never 'ifbbpro_center')."
}

$backendRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$venvPython = Join-Path $backendRoot '.venv\Scripts\python.exe'
$pythonExe = if (Test-Path $venvPython) { $venvPython } else { 'python' }

if (-not (Get-Command $pythonExe -ErrorAction SilentlyContinue)) {
  throw 'Python executable not found.'
}

$prevDb = $env:IFBBPRO_DB_NAME
$prevApi = $env:IFBBPRO_TEST_API_BASE
$serverProc = $null

try {
  $env:IFBBPRO_DB_NAME = $QaDbName
  $env:IFBBPRO_TEST_API_BASE = "http://127.0.0.1:$Port"

  $serverProc = Start-Process -FilePath $pythonExe `
    -ArgumentList '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$Port", '--log-level', 'warning' `
    -WorkingDirectory $backendRoot `
    -WindowStyle Hidden `
    -PassThru

  $healthy = $false
  for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 250
    try {
      $resp = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2
      if ($resp.StatusCode -eq 200) {
        $healthy = $true
        break
      }
    } catch {
      # Wait for uvicorn server to finish binding
    }
  }

  if (-not $healthy) {
    throw "Isolated QA Python server on port $Port did not become healthy."
  }

  $testScripts = @(
    (Join-Path $PSScriptRoot 'test_auth03_backend.py'),
    (Join-Path $PSScriptRoot 'test_sprint0_phase2_qa.py'),
    (Join-Path $PSScriptRoot 'test_sprint0_phase3_tuition_qa.py'),
    (Join-Path $PSScriptRoot 'test_endpoints_smoke.py')
  )
  foreach ($testScript in $testScripts) {
    Write-Output "`n--- Running $(Split-Path -Leaf $testScript) ---"
    & $pythonExe $testScript
    if ($LASTEXITCODE -ne 0) {
      throw "QA backend test script $(Split-Path -Leaf $testScript) failed with exit code $LASTEXITCODE"
    }
  }
} finally {
  if ($serverProc -and -not $serverProc.HasExited) {
    Stop-Process -Id $serverProc.Id -Force -ErrorAction SilentlyContinue
  }
  $env:IFBBPRO_DB_NAME = $prevDb
  $env:IFBBPRO_TEST_API_BASE = $prevApi
}
