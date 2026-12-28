@echo off
title VeritasScreen
cd /d "%~dp0"
where python >nul 2>nul || (echo Python is not installed. Get it from python.org and tick "Add to PATH". & pause & exit /b 1)
where npm >nul 2>nul || (echo Node.js is not installed. Get it from nodejs.org. & pause & exit /b 1)

if not exist ".venv\Scripts\python.exe" (
  echo First run: installing the backend. This is a large download and can take several minutes.
  python -m venv .venv || (pause & exit /b 1)
)
if not exist ".venv\installed.txt" (
  ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt || (echo Backend install failed. & pause & exit /b 1)
  echo done> ".venv\installed.txt"
)
if not exist ".venv\model.txt" (
  echo Downloading the scoring model once, about 420 MB, so the first application is not slow.
  ".venv\Scripts\python.exe" -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-mpnet-base-v2')" && echo done> ".venv\model.txt"
)
if not exist "frontend\node_modules\three" (
  pushd frontend
  call npm install || (echo Frontend install failed. & pause & exit /b 1)
  popd
)

start "VeritasScreen API" /d "%~dp0backend" "%~dp0.venv\Scripts\python.exe" app.py
start "VeritasScreen website" /d "%~dp0frontend" cmd /k npm run dev
timeout /t 8 >nul
start "" http://localhost:5173
