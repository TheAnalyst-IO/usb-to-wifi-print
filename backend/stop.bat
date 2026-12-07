@echo off
TITLE Stop Canon Print Backend
COLOR 0C

echo [*] Stopping any running Canon Print Backend processes on port 8765...

powershell -Command "$conns = Get-NetTCPConnection -LocalPort 8765 -ErrorAction SilentlyContinue; if ($conns) { foreach ($c in $conns) { Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue; Write-Host ('Stopped process ID ' + $c.OwningProcess) } } else { Write-Host 'No backend process found listening on port 8765.' }"

echo.
echo [OK] Done.
pause
