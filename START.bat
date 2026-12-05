@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo   SmartStudy AI - Starting Local Server
echo ==========================================

if not exist ".venv314\Scripts\python.exe" (
    echo Creating Python 3.14 virtual environment...
    py -3.14 -m venv .venv314
    if errorlevel 1 (
        echo Failed to create Python 3.14 virtual environment. Install Python 3.14 and enable the py launcher.
        pause
        exit /b 1
    )
    echo Installing Python dependencies...
    ".venv314\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Dependency installation failed.
        pause
        exit /b 1
    )
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo Created .env from .env.example. Configure MYSQL_PASSWORD and GEMINI_API_KEY before starting.
    notepad ".env"
    exit /b 1
)

echo Starting Flask server on http://127.0.0.1:5000 ...
start "SmartStudy AI Server" /D "%~dp0" ".venv314\Scripts\python.exe" app.py
timeout /t 5 /nobreak >nul
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:5000/api/health' -TimeoutSec 2; if ($r.StatusCode -ne 200) { exit 1 } } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    echo SmartStudy did not become healthy. Check the server window and verify MYSQL_PASSWORD in .env.
    pause
    exit /b 1
)
start "" "http://127.0.0.1:5000"
echo SmartStudy AI is running at http://127.0.0.1:5000
echo Use STOP.bat to stop the server.
endlocal
