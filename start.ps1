$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $root

if (-not (Test-Path -LiteralPath "dist/index.html")) {
  npm.cmd run build
  if ($LASTEXITCODE -ne 0) { throw "前端构建失败。" }
}

$dataDir = Join-Path $root "data"
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
$env:KANGNING_DB = Join-Path $dataDir "kangning.sqlite3"
python -m backend.serve --port 8060
