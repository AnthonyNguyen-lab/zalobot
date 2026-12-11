@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
".venv\Scripts\python.exe" run.py --mo-zalo
if errorlevel 1 (
  echo Khong bat duoc ZaloBot. Xem bot.log trong thu muc du lieu.
  pause
)
