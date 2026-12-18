param(
  [string]$BindHost = '127.0.0.1',
  [int]$Port = 8000,
  [switch]$NoReload,
  [switch]$AllowSystemPython
)

$ErrorActionPreference = 'Stop'

$backendRoot = $PSScriptRoot
$venvPython = Join-Path $backendRoot '.venv\Scripts\python.exe'

if (Test-Path $venvPython) {
  $pythonExe = $venvPython
} elseif ($AllowSystemPython) {
  $pythonExe = 'python'
} else {
  Write-Error @"
Missing standalone virtual environment at '$venvPython'.
Create and install dependencies first:
  python -m venv backend-py\.venv
  .\backend-py\.venv\Scripts\python.exe -m pip install -r backend-py\requirements.txt
"@
  exit 1
}

& $pythonExe -c "import fastapi, uvicorn, pymysql, argon2, bcrypt, httpx, zoneinfo" 2>$null
if ($LASTEXITCODE -ne 0) {
  Write-Error @"
Python interpreter '$pythonExe' is missing required backend dependencies.
Run:
  .\backend-py\.venv\Scripts\python.exe -m pip install -r backend-py\requirements.txt
  .\backend-py\.venv\Scripts\python.exe -m pip check
"@
  exit 1
}

if (-not $env:IFBBPRO_APP_ENV) {
  $env:IFBBPRO_APP_ENV = 'development'
}
Write-Output "[DEV] IFBBPRO_APP_ENV=$($env:IFBBPRO_APP_ENV)"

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
