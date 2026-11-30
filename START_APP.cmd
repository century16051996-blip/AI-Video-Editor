@echo off
chcp 65001 >nul
cd /d "%~dp0"
title AI Video Editor - one-click start
echo ============================================================
echo  AI VIDEO EDITOR - KHOI DONG TAT CA (1 LAN BAM)
echo  Web: http://127.0.0.1:5173  (se tu dong mo trong trinh duyet)
echo  API: http://127.0.0.1:8000/docs
echo  Nhan Ctrl+C de dung toan bo (watcher + API + AI + web).
echo ============================================================
echo.
call npm.cmd run dev
echo.
echo [done] App da dung. Nhan phim bat ky de dong cua so nay...
pause >nul
