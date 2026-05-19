@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Python virtual environment was not found.
  echo Expected: %cd%\.venv\Scripts\python.exe
  pause
  exit /b 1
)

if not exist "logs" mkdir "logs"

echo Starting ByoSync Project 3 API on http://127.0.0.1:8000
start "ByoSync API" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo Starting ByoSync Project 3 Streamlit demo on http://localhost:8501
start "ByoSync Demo" cmd /k ".venv\Scripts\python.exe -m streamlit run demo\streamlit_app.py --server.port 8501 --browser.gatherUsageStats false"

echo.
echo Wait a few seconds, then open:
echo http://localhost:8501
echo.
pause
