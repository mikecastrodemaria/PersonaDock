@echo off
REM PersonaDock Installer - Windows Batch
REM Creates virtual environment and installs dependencies

echo.
echo ====================================
echo   PersonaDock Installer
echo ====================================
echo.

REM Check Python installation
echo [1/3] Checking Python...
where python >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python not found!
    echo Please install Python 3.11+ from https://www.python.org/downloads/
    pause
    exit /b 1
)

python --version
echo [OK] Python found
echo.

REM Create virtual environment
echo [2/3] Creating virtual environment...
if exist "venv" (
    echo [OK] Virtual environment already exists
) else (
    python -m venv venv
    if %ERRORLEVEL% NEQ 0 (
        echo [ERROR] Failed to create virtual environment!
        pause
        exit /b 1
    )
    echo [OK] Virtual environment created
)
echo.

REM Activate and install dependencies
echo [3/3] Installing dependencies...
call venv\Scripts\activate.bat
pip install -r requirements.txt
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Failed to install dependencies!
    pause
    exit /b 1
)
echo.

echo ====================================
echo   Installation complete!
echo ====================================
echo.
echo To start PersonaDock, run: start.bat
echo.
pause
