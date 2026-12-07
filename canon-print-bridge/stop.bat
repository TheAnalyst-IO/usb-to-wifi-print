@echo off
TITLE Stop Canon Print Bridge
COLOR 0C

echo [*] Stopping any running Canon Print Bridge instances on Port 8765...

powershell -Command "$conns = Get-NetTCPConnection -LocalPort 8765 -ErrorAction SilentlyContinue; if ($conns) { foreach ($c in $conns) { Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue; Write-Host ('Stopped process ID ' + $c.OwningProcess) } } else { Write-Host 'No Print Bridge process found listening on port 8765.' }"

echo.
echo [OK] Done.
pause
