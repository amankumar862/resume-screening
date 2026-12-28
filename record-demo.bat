@echo off
title VeritasScreen demo recorder
cd /d "%~dp0"
if not exist ".venv\installed.txt" (echo Run start.bat once first. & pause & exit /b 1)
".venv\Scripts\python.exe" -c "import playwright, imageio_ffmpeg" 2>nul || ".venv\Scripts\python.exe" -m pip install playwright imageio-ffmpeg || (pause & exit /b 1)
".venv\Scripts\python.exe" -m playwright install chromium || (pause & exit /b 1)
".venv\Scripts\python.exe" backend\scripts\demo.py record
echo.
echo Finished. The video is demo-video.mp4 in this folder.
timeout /t 20
