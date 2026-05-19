@echo off
setlocal
echo Stopping local ByoSync demo servers on ports 8000 and 8501...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ports = 8000,8501; foreach ($port in $ports) { Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id $_ -ErrorAction SilentlyContinue } }"
echo Done.
pause
