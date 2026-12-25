@echo off
:: Shared by the other files in this folder. Do not start this file yourself.
:: _prepare.bat <title of the window>: goes to the project root, and gives 1 when Khazad is not installed
cd /d "%~dp0.."
title KHAZAD VOICE - %~1

if exist venv\Scripts\python.exe exit /b 0
echo [ERROR] The Python environment was not found. Run Windows\install.bat first.
pause
exit /b 1
