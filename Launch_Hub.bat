@echo off
title Template ^& Note Hub
setlocal
cd /d "%~dp0"

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0main.py"
    exit /b
)

where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw "%~dp0main.py"
    exit /b
)

where python >nul 2>nul
if %errorlevel%==0 (
    start "" /b python "%~dp0main.py"
    exit /b
)

echo Python 3 was not found in your PATH.
echo Please install Python 3 from https://www.python.org/downloads/
pause