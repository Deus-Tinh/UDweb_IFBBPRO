param(
  [string]$BindHost = '127.0.0.1',
  [int]$Port = 8000,
  [switch]$NoReload
)

$ErrorActionPreference = 'Stop'

$backendRoot = $PSScriptRoot
$venvPython = Join-Path $backendRoot '.venv\Scripts\python.exe'
$pythonExe = if (Test-Path $venvPython) { $venvPython } else { 'python' }

Push-Location $backendRoot
try {
  $uvicornArgs = @('-m', 'uvicorn', 'app.main:app', '--host', $BindHost, '--port', "$Port")
  if (-not $NoReload) {
    $uvicornArgs += '--reload'
  }
  & $pythonExe @uvicornArgs
  exit $LASTEXITCODE
} finally {
  Pop-Location
}
