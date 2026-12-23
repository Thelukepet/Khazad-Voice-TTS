@echo off
cd /d "%~dp0.."

title KHAZAD VOICE - CHECK

if exist venv\Scripts\python.exe goto :check
echo [ERROR] The Python environment was not found. Run install.bat first.
pause
exit /b 1

:check
venv\Scripts\python.exe main.py --check %*
set "RESULT=%errorlevel%"
pause
exit /b %RESULT%
