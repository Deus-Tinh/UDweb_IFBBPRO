<#
.SYNOPSIS
  Start the whole IFBBPRO stack locally with one command (Windows only):
  MySQL (XAMPP) -> Backend FastAPI (new window) -> Frontend Vite (this window).

.EXAMPLE
  npm run dev:all
  powershell -ExecutionPolicy Bypass -File .\start-local.ps1
  powershell -ExecutionPolicy Bypass -File .\start-local.ps1 -XamppPath C:\xampp
  powershell -ExecutionPolicy Bypass -File .\start-local.ps1 -Stop    # stop backend + MySQL

.NOTES
  - XAMPP folder is detected in this order: -XamppPath, $env:XAMPP_HOME, C:\xampp, D:\xampp, E:\xampp.
  - This script only starts services. First-time setup (venv, schema.sql, seed) still follows README.
  - Keep this file ASCII-only: Windows PowerShell 5.1 reads BOM-less files as ANSI.
#>
param(
  [string]$XamppPath = '',
  [int]$BackendPort = 8000,
  [switch]$SkipMySql,
  [switch]$SkipBackend,
  [switch]$Stop
)

$ErrorActionPreference = 'Stop'
$repoRoot = $PSScriptRoot
$dbHost = if ($env:IFBBPRO_DB_HOST) { $env:IFBBPRO_DB_HOST } else { '127.0.0.1' }
$dbPort = if ($env:IFBBPRO_DB_PORT) { [int]$env:IFBBPRO_DB_PORT } else { 3306 }
$dbIsLocal = @('127.0.0.1', 'localhost', '::1') -contains $dbHost.ToLowerInvariant()

function Write-Step([string]$Message) { Write-Host "[dev:all] $Message" -ForegroundColor Cyan }
function Write-Ok([string]$Message) { Write-Host "[dev:all] $Message" -ForegroundColor Green }
function Write-Warn([string]$Message) { Write-Host "[dev:all] $Message" -ForegroundColor Yellow }
function Stop-WithError([string]$Message) {
  Write-Host "[dev:all] $Message" -ForegroundColor Red
  exit 1
}

function Test-TcpPort([string]$TargetHost, [int]$Port) {
  $client = New-Object System.Net.Sockets.TcpClient
  try {
    $task = $client.ConnectAsync($TargetHost, $Port)
    return ($task.Wait(500) -and $client.Connected)
  } catch {
    return $false
  } finally {
    $client.Close()
  }
}

function Wait-TcpPort([string]$TargetHost, [int]$Port, [int]$TimeoutSeconds) {
  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while ((Get-Date) -lt $deadline) {
    if (Test-TcpPort $TargetHost $Port) { return $true }
    Start-Sleep -Milliseconds 500
  }
  return $false
}

function Resolve-XamppPath {
  $candidates = @($XamppPath, $env:XAMPP_HOME, 'C:\xampp', 'D:\xampp', 'E:\xampp') |
    Where-Object { $_ -and $_.Trim() -ne '' }
  foreach ($candidate in $candidates) {
    if (Test-Path (Join-Path $candidate 'mysql\bin\mysqld.exe')) {
      return (Resolve-Path $candidate).Path
    }
  }
  return $null
}

function Get-ProcessInfo([int]$ProcessId) {
  return Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction SilentlyContinue
}

function Get-BackendHealth([string]$BaseUrl, [int]$TimeoutSeconds) {
  # Returns 'ok' (200), 'db' (HTTP error such as 503 DB_UNAVAILABLE) or 'down' (no answer).
  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while ((Get-Date) -lt $deadline) {
    try {
      Invoke-WebRequest -Uri "$BaseUrl/health" -UseBasicParsing -TimeoutSec 3 | Out-Null
      return 'ok'
    } catch {
      if ($_.Exception.Response) { return 'db' }
      Start-Sleep -Milliseconds 700
    }
  }
  return 'down'
}

function Get-RepoViteProcessId {
  # Vite refuses a second dev server for the same project, so detect it up front.
  $nodes = Get-CimInstance Win32_Process -Filter "Name = 'node.exe'" -ErrorAction SilentlyContinue
  foreach ($node in $nodes) {
    $cmd = [string]$node.CommandLine
    if ($cmd -match 'vite' -and $cmd -notmatch '\b(build|preview)\b' -and $cmd.IndexOf($repoRoot, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
      return $node.ProcessId
    }
  }
  return $null
}

function Stop-LocalStack {
  # 1. Backend: kill the top-most uvicorn process (reloader + worker) that owns the backend port.
  $listeners = Get-NetTCPConnection -LocalPort $BackendPort -State Listen -ErrorAction SilentlyContinue
  if (-not $listeners) {
    Write-Step "Backend is not running on port $BackendPort."
  }
  foreach ($ownerId in ($listeners | Select-Object -ExpandProperty OwningProcess -Unique)) {
    $target = Get-ProcessInfo $ownerId
    if (-not $target -or $target.CommandLine -notmatch 'uvicorn') {
      Write-Warn "Port $BackendPort is used by a non-uvicorn process (PID $ownerId). Not touching it."
      continue
    }
    $parent = Get-ProcessInfo $target.ParentProcessId
    while ($parent -and $parent.CommandLine -match 'uvicorn') {
      $target = $parent
      $parent = Get-ProcessInfo $target.ParentProcessId
    }
    & taskkill.exe /PID $target.ProcessId /T /F | Out-Null
    Write-Ok "Stopped backend (uvicorn PID $($target.ProcessId))."
  }

  # 2. MySQL: clean shutdown through mysqladmin (XAMPP's mysql_stop.bat is often broken).
  if (-not $dbIsLocal) {
    Write-Step "DB host '$dbHost' is not local. Skipping MySQL shutdown."
    return
  }
  if (-not (Test-TcpPort $dbHost $dbPort)) {
    Write-Step "MySQL is not running on port $dbPort."
    return
  }
  $xampp = Resolve-XamppPath
  if (-not $xampp) {
    Write-Warn 'XAMPP not found. Stop MySQL from XAMPP Control Panel.'
    return
  }
  $dbUser = if ($env:IFBBPRO_DB_USER) { $env:IFBBPRO_DB_USER } else { 'root' }
  $previousPwd = $env:MYSQL_PWD
  $previousEap = $ErrorActionPreference
  $env:MYSQL_PWD = if ($null -ne $env:IFBBPRO_DB_PASS) { $env:IFBBPRO_DB_PASS } else { '' }
  $ErrorActionPreference = 'Continue'
  try {
    & (Join-Path $xampp 'mysql\bin\mysqladmin.exe') -h $dbHost -P $dbPort -u $dbUser shutdown 2>&1 |
      ForEach-Object { Write-Warn "mysqladmin: $_" }
  } finally {
    $ErrorActionPreference = $previousEap
    $env:MYSQL_PWD = $previousPwd
  }
  $deadline = (Get-Date).AddSeconds(15)
  while ((Test-TcpPort $dbHost $dbPort) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 500 }
  if (Test-TcpPort $dbHost $dbPort) {
    Write-Warn 'MySQL is still running. Stop it from XAMPP Control Panel.'
  } else {
    Write-Ok 'Stopped MySQL.'
  }
}

if ($Stop) {
  Stop-LocalStack
  exit 0
}

# ---------------------------------------------------------------- preflight
if (-not (Test-Path (Join-Path $repoRoot 'node_modules'))) {
  Stop-WithError 'Missing node_modules. Run: npm install'
}
if (-not $SkipBackend -and -not (Test-Path (Join-Path $repoRoot 'backend-py\.venv\Scripts\python.exe'))) {
  Stop-WithError ('Missing backend virtual environment. Run (see README):' +
    "`n  python -m venv backend-py\.venv" +
    "`n  .\backend-py\.venv\Scripts\python.exe -m pip install -r backend-py\requirements.txt")
}

# ---------------------------------------------------------------- 1. MySQL
if ($SkipMySql) {
  Write-Step 'Skipping MySQL (-SkipMySql).'
} elseif (Test-TcpPort $dbHost $dbPort) {
  Write-Ok "MySQL is already running at ${dbHost}:${dbPort}."
} elseif (-not $dbIsLocal) {
  Write-Warn "MySQL at ${dbHost}:${dbPort} is not reachable and is not local. Backend may report DB_UNAVAILABLE."
} else {
  $xampp = Resolve-XamppPath
  if (-not $xampp) {
    Stop-WithError 'XAMPP not found. Pass -XamppPath <folder>, set $env:XAMPP_HOME, or start MySQL manually and use -SkipMySql.'
  }
  Write-Step "Starting MySQL from $xampp (minimized window, do not close it)..."
  Start-Process -FilePath (Join-Path $xampp 'mysql_start.bat') -WorkingDirectory $xampp -WindowStyle Minimized
  if (-not (Wait-TcpPort $dbHost $dbPort 30)) {
    Stop-WithError "MySQL did not open port $dbPort within 30s. Check the MySQL window or XAMPP Control Panel."
  }
  Write-Ok "MySQL is running at ${dbHost}:${dbPort}."
}

# ---------------------------------------------------------------- 2. Backend
$backendUrl = "http://localhost:$BackendPort"
if ($SkipBackend) {
  Write-Step 'Skipping backend (-SkipBackend).'
} else {
  if (Test-TcpPort '127.0.0.1' $BackendPort) {
    Write-Ok "Port $BackendPort is already in use, reusing the running backend."
    $healthTimeout = 5
  } else {
    Write-Step "Starting backend FastAPI at $backendUrl (new window)..."
    $startDev = Join-Path $repoRoot 'backend-py\start-dev.ps1'
    Start-Process -FilePath 'powershell.exe' -WorkingDirectory $repoRoot -ArgumentList @(
      '-NoExit', '-NoProfile', '-ExecutionPolicy', 'Bypass',
      '-File', "`"$startDev`"", '-Port', "$BackendPort"
    )
    $healthTimeout = 40
  }

  switch (Get-BackendHealth $backendUrl $healthTimeout) {
    'ok' { Write-Ok "Backend is healthy: $backendUrl/health (Swagger: $backendUrl/docs)." }
    'db' { Write-Warn "Backend is up but reports DB_UNAVAILABLE: MySQL is down or database 'ifbbpro_center' is not imported (see README)." }
    default { Write-Warn "Backend did not answer /health within ${healthTimeout}s. Check the backend window for errors." }
  }
}

# ---------------------------------------------------------------- 3. Frontend
$frontendPid = Get-RepoViteProcessId
if ($frontendPid) {
  Write-Ok "Frontend Vite of this project is already running (PID $frontendPid) at http://localhost:5173."
  exit 0
}
if ($BackendPort -ne 8000 -and -not $env:VITE_API_BASE_URL) {
  $env:VITE_API_BASE_URL = $backendUrl
}
Write-Step 'Starting frontend Vite (Ctrl+C to stop). Backend/MySQL keep running; stop them with: npm run dev:stop'
Push-Location $repoRoot
try {
  & npm run dev
  exit $LASTEXITCODE
} finally {
  Pop-Location
}
