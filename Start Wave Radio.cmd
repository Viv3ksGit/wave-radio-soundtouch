@echo off
cd /d "%~dp0"
title Wave Radio
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto failed
if not exist ".venv\wave-ready" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
  echo installed > ".venv\wave-ready"
)
".venv\Scripts\python.exe" radio.py
if not errorlevel 1 exit /b
:failed
echo Check Python 3.11 or later is installed and on PATH.
pause
