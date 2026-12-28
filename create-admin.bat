@echo off
title Create an admin login
cd /d "%~dp0backend"
if not exist "..\.venv\Scripts\python.exe" (echo Run start.bat once first. & pause & exit /b 1)
set /p EMAIL=Admin email: 
"..\.venv\Scripts\python.exe" -m scripts.provision_admin --email "%EMAIL%"
pause
