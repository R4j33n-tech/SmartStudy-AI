@echo off
setlocal
echo Stopping SmartStudy AI server...

powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*SmartStudy-AI*app.py*' -or ($_.Name -eq 'python.exe' -and $_.CommandLine -eq '.venv\Scripts\python.exe app.py') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; Write-Host ('Stopped PID ' + $_.ProcessId) }"

echo SmartStudy AI server stopped.
endlocal
