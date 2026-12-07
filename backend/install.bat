@echo off
TITLE Install Canon Print Backend Auto-Start Task
COLOR 0B

echo =======================================================================
echo        CANON PRINT BACKEND — AUTOMATIC STARTUP INSTALLER
echo =======================================================================
echo.
echo This registers a Windows Scheduled Task to launch the backend silently
echo in the background whenever you log into Windows.
echo.

set SCRIPT_DIR=%~dp0
set RUN_SCRIPT=%SCRIPT_DIR%run_server.py

for /f "delims=" %%i in ('where pythonw.exe 2^>nul') do set PYTHONW_PATH=%%i

if not defined PYTHONW_PATH (
    echo [ERROR] pythonw.exe could not be found automatically.
    echo Please ensure Python is added to your system PATH.
    pause
    exit /b 1
)

echo [*] Pythonw Path:  %PYTHONW_PATH%
echo [*] Target Script: %RUN_SCRIPT%
echo.

schtasks /Create /TN "CanonPrintBackend" /TR "\"%PYTHONW_PATH%\" \"%RUN_SCRIPT%\"" /SC ONLOGON /RL HIGHEST /F

if %ERRORLEVEL% EQU 0 (
    echo.
    echo [SUCCESS] Scheduled Task 'CanonPrintBackend' registered successfully!
    echo The backend will start automatically upon user login.
    echo.
    echo To start it immediately right now, run:
    echo     schtasks /Run /TN "CanonPrintBackend"
) else (
    echo.
    echo [ERROR] Failed to register task. Please right-click and 'Run as Administrator'.
)

pause
