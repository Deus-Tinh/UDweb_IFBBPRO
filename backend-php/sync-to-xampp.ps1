param(
  [string]$XamppRoot = $(if (Test-Path 'D:\xampp') { 'D:\xampp' } else { 'C:\xampp' })
)

$ErrorActionPreference = 'Stop'
$source = $PSScriptRoot
$target = Join-Path $XamppRoot 'htdocs\ifbbpro-api'

if (-not (Test-Path -LiteralPath (Join-Path $XamppRoot 'htdocs'))) {
  throw "Khong tim thay thu muc htdocs tai $XamppRoot. Hay truyen -XamppRoot <duong-dan-xampp>."
}

New-Item -ItemType Directory -Force -Path $target | Out-Null
Get-ChildItem -LiteralPath $source -Force | Where-Object { $_.Name -notin @('sync-to-xampp.ps1', 'tests', 'scripts') } | ForEach-Object {
  Copy-Item -LiteralPath $_.FullName -Destination $target -Recurse -Force
}

Write-Output "Da dong bo backend-php -> $target"
Write-Output "API Health URL: http://localhost/ifbbpro-api/health"
