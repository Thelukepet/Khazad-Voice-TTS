@echo off
setlocal
cd /d "%~dp0.."

title KHAZAD VOICE - CONFIGURATION AND LAB
color 0B

echo ==========================================================
echo              KHAZAD VOICE CONFIGURATION
echo    "Forge your settings. Config your settings for CPU or GPU."
echo ==========================================================
echo.

if exist venv\Scripts\python.exe goto :ffmpeg
echo [ERROR] The Python environment was not found. Run install.bat first.
pause
exit /b 1

:ffmpeg
where ffmpeg >nul 2>&1
if not errorlevel 1 goto :start

echo [NOTE] FFmpeg was not found. Voice Lab needs it to add your own voice recordings.
echo        Everything else works without it.
echo.
set "ANSWER="
set /p "ANSWER=Install FFmpeg with winget? (y/n): "
if /i not "%ANSWER%"=="y" goto :start

winget install -e --id Gyan.FFmpeg
if not "%errorlevel%"=="0" goto :ffmpeg_failed
echo.
echo [IMPORTANT] FFmpeg is installed. Close this window and start configure.bat again.
pause
exit /b 0

:ffmpeg_failed
echo [NOTE] That did not work. You can install FFmpeg yourself later.

:start
echo.
echo [INFO] Starting Voice Lab...
venv\Scripts\python.exe main.py --voice-lab
if not "%errorlevel%"=="0" pause
