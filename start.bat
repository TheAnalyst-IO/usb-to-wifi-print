@echo off
TITLE Canon PIXMA G2010 Wireless Print Server
COLOR 0B

echo =======================================================================
echo          CANON PIXMA G2010 WIRELESS PRINT SERVER (WINDOWS 10)
echo =======================================================================
echo.

:: 1. Check Python
python --version >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not found in your PATH!
    echo Please install Python 3.9+ from https://www.python.org/
    pause
    exit /b 1
)

:: 2. Check / Install requirements
echo [*] Checking dependencies...
pip install -r requirements.txt --quiet
IF %ERRORLEVEL% NEQ 0 (
    echo [WARNING] Some dependencies might have failed to install. Continuing...
)

echo.
echo [*] Starting Canon PIXMA G2010 Print Server on Port 8765...
echo [*] Android phones on the same Wi-Fi can connect to this laptop.
echo.

:: 3. Launch Server with Python
python main.py

pause
