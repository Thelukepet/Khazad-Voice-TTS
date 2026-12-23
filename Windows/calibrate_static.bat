@echo off
call "%~dp0_prepare.bat" "STATIC CALIBRATION"
if not "%errorlevel%"=="0" exit /b 1

venv\Scripts\python.exe main.py --calibrate static
set "RESULT=%errorlevel%"
pause
exit /b %RESULT%
