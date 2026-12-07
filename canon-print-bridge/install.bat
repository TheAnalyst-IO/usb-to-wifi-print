@echo off
TITLE Install Canon Print Bridge Auto-Start Task
COLOR 0B

echo =======================================================================
echo          CANON PIXMA G2010 PRINT BRIDGE — SCHEDULED TASK INSTALLER
echo =======================================================================
echo.
echo This will create a Windows Scheduled Task to automatically start the
echo Canon Print Bridge in the background when you log into Windows.
echo.

set SCRIPT_DIR=%~dp0
set RUN_SCRIPT=%SCRIPT_DIR%run_bridge.py

:: Find pythonw executable
for /f "delims=" %%i in ('where pythonw.exe 2^>nul') do set PYTHONW_PATH=%%i

if not defined PYTHONW_PATH (
    echo [ERROR] pythonw.exe could not be found automatically.
    echo Please ensure Python is added to your system PATH.
    pause
    exit /b 1
)

echo [*] Using Pythonw:   %PYTHONW_PATH%
echo [*] Target Script:   %RUN_SCRIPT%
echo.

schtasks /Create /TN "CanonPrintBridge" /TR "\"%PYTHONW_PATH%\" \"%RUN_SCRIPT%\"" /SC ONLOGON /RL HIGHEST /F

if %ERRORLEVEL% EQU 0 (
    echo.
    echo [SUCCESS] Scheduled Task 'CanonPrintBridge' has been created!
    echo The bridge will automatically run in the background upon login.
    echo.
    echo To start it immediately right now, run:
    echo     schtasks /Run /TN "CanonPrintBridge"
) else (
    echo.
    echo [ERROR] Failed to create Scheduled Task. Please run this script as Administrator.
)

pause
