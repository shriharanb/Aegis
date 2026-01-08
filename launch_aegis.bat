@echo off
REM Project Aegis - Launcher Script
REM This script launches the Streamlit application using portable Python

echo.
echo ========================================
echo    Project Aegis - Privacy AI Firewall
echo ========================================
echo.

REM Get the directory where this script is located
set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%"

REM Check if Python portable exists
if not exist "python_portable\python.exe" (
    echo [ERROR] Portable Python not found!
    echo Please follow SETUP_GUIDE.md to install WinPython first.
    echo.
    pause
    exit /b 1
)

REM Find Python executable
for /d %%i in (python_portable) do set PYTHON_PATH=%%i\python.exe

@REM REM Check if .env exists
@REM if not exist ".env" (
@REM     echo [WARNING] .env file not found!
@REM     echo Please copy .env.template to .env and add your API keys.
@REM     echo.
@REM     pause
@REM     exit /b 1
@REM )

echo [INFO] Starting Aegis Application...
echo [INFO] Python: %PYTHON_PATH%
echo.

REM Launch Streamlit
"%PYTHON_PATH%" -m streamlit run app.py

pause
