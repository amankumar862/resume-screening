@echo off
title VeritasScreen demo
cd /d "%~dp0"
if not exist ".venv\installed.txt" (echo Run start.bat once first. & pause & exit /b 1)
echo Demo mode uses invented people and its own database. Your real data is not touched.
".venv\Scripts\python.exe" backend\scripts\demo.py serve
pause
