@echo off
setlocal

echo.
echo ============================================================
echo    AEGIS - Zero Trace GenAI Proxy
echo    http://localhost:5000
echo ============================================================
echo.

REM Change to the script's directory
set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"

REM ---- Python resolution ----
REM Prefer portable Python if bundled on USB
if exist "python_portable\python.exe" (
    set "PYTHON=%SCRIPT_DIR%python_portable\python.exe"
    echo [INFO] Using portable Python: %SCRIPT_DIR%python_portable\python.exe
) else (
    REM Fall back to system Python
    where python >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Python not found.
        echo         Either place a portable Python at python_portable\python.exe
        echo         or install Python and add it to PATH.
        echo.
        pause
        exit /b 1
    )
    set "PYTHON=python"
    echo [INFO] Using system Python
)

REM ---- Optional: create .env from template if missing ----
if not exist ".env" (
    if exist ".env.template" (
        copy ".env.template" ".env" >nul
        echo [INFO] Created .env from template. Add your API keys inside it.
    )
)

echo.
echo [INFO] Starting AEGIS Flask server...
echo [INFO] The app will open automatically in your browser.
echo [INFO] Press Ctrl+C in this window to stop the server.
echo.

REM Launch Flask server (server.py auto-opens the browser after 1.5 s)
"%PYTHON%" server.py

pause
