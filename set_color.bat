@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
    .venv\Scripts\python.exe set_color.py red
) else (
    .venv\Scripts\python.exe set_color.py %*
)
