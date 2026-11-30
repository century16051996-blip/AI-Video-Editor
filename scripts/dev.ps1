$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Stop-Tree {
    param([int]$TargetId)
    $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $TargetId" -ErrorAction SilentlyContinue)
    foreach ($child in $children) {
        Stop-Tree -TargetId $child.ProcessId
    }
    Stop-Process -Id $TargetId -Force -ErrorAction SilentlyContinue
}

Write-Host "[dev] Kiểm tra môi trường..." -ForegroundColor Cyan
python scripts\check_env.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[dev] Khởi động Watcher + AI (:8001) + API (:8000) + Web (:5173)..." -ForegroundColor Cyan

$watch = Start-Process python -ArgumentList '-m','apps.api.folder_watcher' -PassThru -NoNewWindow
$ai    = Start-Process python -ArgumentList '-m','uvicorn','apps.ai.main:app','--host','127.0.0.1','--port','8001' -PassThru -NoNewWindow
$api   = Start-Process python -ArgumentList '-m','uvicorn','apps.api.main:app','--host','127.0.0.1','--port','8000' -PassThru -NoNewWindow
$web   = Start-Process cmd.exe -ArgumentList '/c','npm.cmd --prefix apps/web run dev' -PassThru -NoNewWindow

$webUrl = "http://127.0.0.1:5173"
$webReady = $false
for ($i = 0; $i -lt 60; $i++) {
    try {
        $response = Invoke-WebRequest -Uri $webUrl -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
        if ($response.StatusCode -eq 200) { $webReady = $true; break }
    } catch {
        Start-Sleep -Milliseconds 500
    }
}
if ($webReady) {
    Start-Process $webUrl
    Write-Host "[dev] Đã mở trình duyệt: $webUrl" -ForegroundColor Green
} else {
    Write-Host "[dev] Web chưa sẵn sàng sau 30s. Mở thủ công: $webUrl" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "  Web     -> $webUrl" -ForegroundColor Green
Write-Host "  API     -> http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host "  AI      -> http://127.0.0.1:8001/docs" -ForegroundColor Green
Write-Host "  Watcher -> WATCH_DIR trong .env (mặc định ./storage/incoming), tự analyze khi đủ WATCH_MIN_VIDEOS=3" -ForegroundColor Green
Write-Host "  Ctrl+C để dừng toàn bộ." -ForegroundColor Yellow

try {
    Wait-Process -Id $watch.Id, $ai.Id, $api.Id, $web.Id
}
finally {
    foreach ($p in @($watch, $ai, $api, $web)) {
        if ($p -and -not $p.HasExited) { Stop-Tree -TargetId $p.Id }
    }
}
