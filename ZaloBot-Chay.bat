@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
start "ZaloBot" /min ".venv\Scripts\python.exe" run.py
