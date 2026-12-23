@echo off
setlocal enabledelayedexpansion

:: Change working directory to the project root so all paths resolve correctly
cd /d "%~dp0.."

title KHAZAD VOICE TTS - INSTALLER
color 0E

echo ==========================================================
echo                 KHAZAD VOICE TTS
echo      "Baruk Khazad! The Voice of the Dwarves is upon you!"
echo ==========================================================
echo.

:: --- 1. Tool Checks (Git & Python) ---

:: Check for Git
git --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Git is not installed.
    echo The Khazad cannot work without their tools.
    pause
    exit
)

:: Try to find Python 3.12 (preferred) or fallback to system python
set PYTHON_CMD=python
py -3.12 --version >nul 2>&1
if %errorlevel%==0 (
    echo [INFO] Found Python 3.12 via launcher.
    set PYTHON_CMD=py -3.12
) else (
    :: Fallback check
    python --version >nul 2>&1
    if !errorlevel! neq 0 (
        echo [ERROR] Python is not installed or not in PATH.
        echo Please install Python 3.12 and tick "Add to PATH".
        pause
        exit
    )
)

echo [INFO] Using Python: %PYTHON_CMD%
echo.
echo [1/6] Igniting the Forge (Creating Virtual Environment)...
%PYTHON_CMD% -m venv venv
if %errorlevel% neq 0 goto :error

echo [2/6] Stoking the Fires (Activating Environment)...
call venv\Scripts\activate

echo [3/6] Sharpening the Axe (Updating Setup Tools)...
python -m pip install --upgrade pip setuptools wheel

:: --- 3. PyTorch Setup. The versions are in installer\versions.py ---
echo.
echo [4/6] Summoning the Voice (Installing PyTorch)...
echo ==================================================
echo           SELECT YOUR GPU DRIVER VERSION
echo ==================================================
echo.
echo [1] CUDA 12.1 (Legacy   - driver 527+, RTX 20/30/40 series)
echo [2] CUDA 12.6 (Standard - driver 560+, RTX 20/30/40 series, recommended)
echo [3] CUDA 12.8 (Latest   - driver 570+, required for RTX 50-series)
echo [4] CPU Only  (Slow - OmniVoice voice cloning will NOT be available)
echo.
set /p choice="Enter selection [1, 2, 3, or 4]: "

if not "%choice%"=="1" if not "%choice%"=="2" if not "%choice%"=="3" set choice=4
set torch_arguments=
for /f "delims=" %%a in ('python installer\versions.py --torch %choice%') do set torch_arguments=%%a
if "%torch_arguments%"=="" goto :error
pip install %torch_arguments%
if %errorlevel% neq 0 goto :error
:: Version 3 installed this. Without the libraries of FFmpeg it stops writing out a voice recording
pip uninstall -y torchcodec

:: --- 4. All other packages, in the versions that were tested ---
echo.
echo [5/6] Finalizing the Craft (Installing Main Requirements)...
pip install -r installer\requirements.txt
if %errorlevel% neq 0 goto :error
pip install --no-deps .
if %errorlevel% neq 0 goto :error

:: --- 5. NLTK Data Download ---
echo.
echo [6/6] Teaching the Runes (Downloading NLTK Data)...
python -c "import nltk; nltk.download('punkt'); nltk.download('punkt_tab'); nltk.download('averaged_perceptron_tagger')"

echo.
echo ==================================================
echo           INSTALLATION COMPLETE!
echo ==================================================
echo The Khazad Voice TTS is ready. Follow the calibrate instructions on the github page.
pause
exit /b

:error
echo.
echo ==================================================
echo [ERROR] The installation failed!
echo Check the error message above.
echo ==================================================
pause
exit /b
