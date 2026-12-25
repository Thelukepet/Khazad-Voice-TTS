@echo off
:: Shared by the start_ files. Do not start this file yourself.
:: _start.bat <mode> <name>: asks for voice mix, and starts Khazad
setlocal
color 0E
call "%~dp0_prepare.bat" "%~2 MODE"
if not "%errorlevel%"=="0" exit /b 1

echo [INFO] Starting %~2 Mode...
echo.
echo   1. %~2 Mode
echo   2. %~2 Mode + Voice Mix [Experimental]
echo.
set "CHOICE="
set /p "CHOICE=Enter choice (1 or 2): "
set "VOICE_MIX="
if "%CHOICE%"=="2" set "VOICE_MIX=--voice-mix"

venv\Scripts\python.exe main.py --mode %~1 %VOICE_MIX%
set "RESULT=%errorlevel%"
if not "%RESULT%"=="0" echo [ERROR] Khazad stopped with code %RESULT%. The reason is above. Windows\check.bat tests every part.
pause
exit /b %RESULT%
