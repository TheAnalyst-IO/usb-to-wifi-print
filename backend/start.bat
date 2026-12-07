@echo off
TITLE Canon PIXMA G2010 Print Backend
COLOR 0A

echo =======================================================================
echo         CANON PIXMA G2010 WIRELESS PRINT BACKEND (FASTAPI)
echo =======================================================================
echo.

cd /d "%~dp0"

python --version >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not found in your PATH.
    pause
    exit /b 1
)

IF "%1"=="/background" (
    echo [*] Starting backend in background via pythonw...
    start "" pythonw run_server.py
    echo [OK] Backend launched in background. Check http://127.0.0.1:8765/api/health
    exit /b 0
)

echo [*] Starting backend on 0.0.0.0:8765 (Press Ctrl+C to terminate)...
python -m uvicorn app.main:app --host 0.0.0.0 --port 8765

pause
