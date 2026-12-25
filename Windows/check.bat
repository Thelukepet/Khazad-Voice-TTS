@echo off
call "%~dp0_prepare.bat" "CHECK"
if not "%errorlevel%"=="0" exit /b 1

venv\Scripts\python.exe main.py --check %*
set "RESULT=%errorlevel%"
pause
exit /b %RESULT%
