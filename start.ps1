# 一键启动云笺文档在线管理系统（同时监听 HTTP 8000 与 HTTPS 8443）
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$EnvFile = Join-Path $Root "backend\.env"

if ((Get-Content $EnvFile -Raw) -match "DB_PASSWORD=CHANGE_ME") {
    Write-Host "[提示] 请先在 backend\.env 中将 DB_PASSWORD=CHANGE_ME 改为你的 MySQL root 密码！" -ForegroundColor Yellow
    exit 1
}

# 检查 MySQL84 服务是否运行
$svc = Get-Service -Name "MySQL84" -ErrorAction SilentlyContinue
if ($svc -and $svc.Status -ne "Running") {
    Write-Host "[提示] MySQL84 服务当前未运行，请先启动 MySQL84 服务后再运行本脚本。" -ForegroundColor Yellow
    exit 1
}

Set-Location (Join-Path $Root "backend")
& ".\.venv\Scripts\python.exe" "run_server.py"
