@echo off
TITLE Canon PIXMA G2010 Print Bridge
COLOR 0A

echo =======================================================================
echo          CANON PIXMA G2010 LIGHTWEIGHT PRINT BRIDGE (FASTAPI)
echo =======================================================================
echo.

cd /d "%~dp0"

:: Check Python
python --version >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or not in your PATH.
    pause
    exit /b 1
)

IF "%1"=="/background" (
    echo [*] Launching Canon Print Bridge in background via pythonw...
    start "" pythonw run_bridge.py
    echo [OK] Bridge launched in background. Check http://127.0.0.1:8765/api/health
    exit /b 0
)

echo [*] Starting Print Bridge in foreground (Press Ctrl+C to stop)...
python -m uvicorn app.main:app --host 0.0.0.0 --port 8765

pause
