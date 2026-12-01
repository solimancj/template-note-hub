@echo off
title Build Template ^& Note Hub EXE
setlocal
cd /d "%~dp0"

echo ============================================
echo   Template ^& Note Hub - Single EXE Builder
echo ============================================
echo.

:: 1. Verify project files exist
if not exist "main.py" (
    echo [ERROR] main.py not found in "%~dp0".
    echo Please place Build_Exe.bat in the same folder as main.py.
    pause
    exit /b 1
)

:: 2. Find a working Python 3 executable
set "PY_CMD="
python --version >nul 2>nul
if not errorlevel 1 set "PY_CMD=python"

if not defined PY_CMD (
    py -3 --version >nul 2>nul
    if not errorlevel 1 set "PY_CMD=py -3"
)

if not defined PY_CMD (
    echo [ERROR] Python 3 was not found.
    echo Please install Python 3 from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/4] Using Python:
%PY_CMD% --version
echo.

:: 3. Ensure PyInstaller is installed
echo [2/4] Checking PyInstaller...
%PY_CMD% -m PyInstaller --version >nul 2>nul
if errorlevel 1 (
    echo PyInstaller not found. Installing via pip...
    %PY_CMD% -m pip install --upgrade pyinstaller
    if errorlevel 1 (
        echo.
        echo [ERROR] Failed to install PyInstaller. Check your internet connection.
        pause
        exit /b 1
    )
)
echo.

:: 4. Clean previous build artifacts
if exist "build" rmdir /s /q "build"
if exist "dist\TemplateNoteHub.exe" del /f /q "dist\TemplateNoteHub.exe"
if exist "TemplateNoteHub.spec" del /f /q "TemplateNoteHub.spec"

:: Automatically detect custom icon (prefers "NOTE HUB.ico", then "icon.ico", then any .ico)
set "ICON_FILE="
for %%I in (*.ico) do set "ICON_FILE=%%I"
if exist "icon.ico" set "ICON_FILE=icon.ico"
if exist "NOTE HUB.ico" set "ICON_FILE=NOTE HUB.ico"

:: 5. Compile into a single standalone EXE
echo [3/4] Compiling into single EXE (this may take 15-45 seconds)...
if defined ICON_FILE (
    echo Found "%ICON_FILE%" - embedding custom icon...
    %PY_CMD% -m PyInstaller ^
        --noconfirm ^
        --clean ^
        --onefile ^
        --windowed ^
        --paths "." ^
        --name "TemplateNoteHub" ^
        --icon "%ICON_FILE%" ^
        --add-data "%ICON_FILE%;." ^
        main.py
) else (
    echo [WARNING] No .ico file found in "%~dp0". Using default icon.
    %PY_CMD% -m PyInstaller ^
        --noconfirm ^
        --clean ^
        --onefile ^
        --windowed ^
        --paths "." ^
        --name "TemplateNoteHub" ^
        main.py
)

if errorlevel 1 (
    echo.
    echo [ERROR] Build failed. Make sure TemplateNoteHub.exe is closed and check the log above.
    pause
    exit /b 1
)

:: 6. Remove temporary build files
echo.
echo [4/4] Cleaning temporary build files...
if exist "build" rmdir /s /q "build"
if exist "TemplateNoteHub.spec" del /f /q "TemplateNoteHub.spec"

:: Refresh Windows Explorer icon cache so the new EXE icon shows immediately
ie4uinit.exe -show >nul 2>nul

echo.
echo ============================================
echo   BUILD SUCCESSFUL!
echo   Output: %~dp0dist\TemplateNoteHub.exe
echo ============================================
echo.
pause