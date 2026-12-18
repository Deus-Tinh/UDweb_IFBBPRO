param(
  [string]$QaDbName = 'ifbbpro_center_qa',
  [int]$Port = 18080
)

$ErrorActionPreference = 'Stop'

if ($QaDbName -eq 'ifbbpro_center' -or (-not ($QaDbName.EndsWith('_qa') -or $QaDbName.EndsWith('_test')))) {
  throw "Refused: QaDbName must end with '_qa' or '_test' (never 'ifbbpro_center')."
}

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot '..\..')
$phpExe = @('D:\xampp\php\php.exe', 'C:\xampp\php\php.exe', 'php') | Where-Object {
  (Test-Path $_) -or (Get-Command $_ -ErrorAction SilentlyContinue)
} | Select-Object -First 1

if (-not $phpExe) {
  throw 'PHP executable not found.'
}

$prevDb = $env:IFBBPRO_DB_NAME
$prevApi = $env:IFBBPRO_TEST_API_BASE
$serverProc = $null

try {
  $env:IFBBPRO_DB_NAME = $QaDbName
  $env:IFBBPRO_TEST_API_BASE = "http://127.0.0.1:$Port"

  $routerFile = Join-Path $repoRoot 'backend-php\index.php'
  $serverProc = Start-Process -FilePath $phpExe `
    -ArgumentList '-S', "127.0.0.1:$Port", $routerFile `
    -WorkingDirectory $repoRoot `
    -WindowStyle Hidden `
    -PassThru

  $healthy = $false
  for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 250
    try {
      $resp = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2
      if ($resp.StatusCode -eq 200) {
        $healthy = $true
        break
      }
    } catch {
      # Wait for built-in PHP server to finish binding
    }
  }

  if (-not $healthy) {
    throw "Isolated QA PHP server on port $Port did not become healthy."
  }

  $testScripts = @(
    (Join-Path $PSScriptRoot 'auth03_backend_test.php'),
    (Join-Path $PSScriptRoot 'sprint0_phase2_qa_test.php'),
    (Join-Path $PSScriptRoot 'sprint0_phase3_tuition_qa_test.php')
  )
  foreach ($testScript in $testScripts) {
    Write-Output "`n--- Running $(Split-Path -Leaf $testScript) ---"
    & $phpExe $testScript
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
