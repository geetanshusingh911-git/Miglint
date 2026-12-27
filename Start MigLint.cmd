@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>&1 || (echo Install Python 3.12 with pip and add it to PATH. & pause & exit /b 1)
python launcher.py
if errorlevel 1 pause
