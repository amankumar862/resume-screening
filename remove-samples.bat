@echo off
title Remove sample data
cd /d "%~dp0"
if not exist ".venv\installed.txt" (echo Run start.bat once first. & pause & exit /b 1)
".venv\Scripts\python.exe" backend\scripts\samples.py remove > samples-result.txt 2>&1
type samples-result.txt
pause
