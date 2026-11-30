$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "[dev] Kiểm tra môi trường..." -ForegroundColor Cyan
python scripts\check_env.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[dev] Khởi động AI service (:8001), API (:8000), Web (:5173)..." -ForegroundColor Cyan

$ai  = Start-Process python -ArgumentList '-m','uvicorn','apps.ai.main:app','--host','127.0.0.1','--port','8001' -PassThru -NoNewWindow
$api = Start-Process python -ArgumentList '-m','uvicorn','apps.api.main:app','--host','127.0.0.1','--port','8000' -PassThru -NoNewWindow
$web = Start-Process cmd.exe -ArgumentList '/c','npm.cmd --prefix apps/web run dev' -PassThru -NoNewWindow

Write-Host ""
Write-Host "  Web  -> http://127.0.0.1:5173" -ForegroundColor Green
Write-Host "  API  -> http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host "  AI   -> http://127.0.0.1:8001/docs" -ForegroundColor Green
Write-Host "  Ctrl+C để dừng tất cả." -ForegroundColor Yellow

function Stop-Tree {
    param([int]$TargetId)
    $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $TargetId" -ErrorAction SilentlyContinue)
    foreach ($child in $children) {
        Stop-Tree -TargetId $child.ProcessId
    }
    Stop-Process -Id $TargetId -Force -ErrorAction SilentlyContinue
}

try {
    Wait-Process -Id $ai.Id, $api.Id, $web.Id
}
finally {
    foreach ($p in @($ai, $api, $web)) {
        if ($p -and -not $p.HasExited) { Stop-Tree -TargetId $p.Id }
    }
}
