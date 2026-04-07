@echo off
setlocal EnableExtensions
title Jarvis Ludomans V1 - Boot

set "PROJECT_DIR=%~dp0"
cd /d "%PROJECT_DIR%"

set "PYTHON=%LocalAppData%\Programs\Python\Python314\python.exe"

echo.
echo ========================================
echo    JARVIS LUDOMANS V1 - SYSTEM BOOT
echo ========================================
echo.

:: Python check
if not exist "%PYTHON%" (
    echo [ERROR] Python 3.14 not found.
    echo Install: winget install --source winget --id Python.Python.3.14 -e
    echo.
    pause
    exit /b 1
)

:: Check/recreate venv if broken
if exist "%PROJECT_DIR%\.venv\Scripts\python.exe" (
    "%PROJECT_DIR%\.venv\Scripts\python.exe" -c "import vosk; import sounddevice" 2>nul
    if errorlevel 1 (
        echo [Jarvis] Dependencies check failed, rebuilding venv...
        rmdir /s /q "%PROJECT_DIR%\.venv"
    )
)

if not exist "%PROJECT_DIR%\.venv\Scripts\python.exe" (
    echo [Jarvis] Creating virtual environment...
    "%PYTHON%" -m venv "%PROJECT_DIR%\.venv"
)

:: Install requirements only if needed
echo [Jarvis] Checking dependencies...
"%PROJECT_DIR%\.venv\Scripts\python.exe" -m pip install -q -r "%PROJECT_DIR%requirements.txt" --disable-pip-version-check

echo [Jarvis] Starting Jarvis Ludomans V1...
echo.

:: Run with visible console for debugging
"%PROJECT_DIR%\.venv\Scripts\python.exe" "%PROJECT_DIR%app.py"

if errorlevel 1 (
    echo.
    echo [ERROR] Jarvis crashed. Check output above.
    echo.
    pause
)
