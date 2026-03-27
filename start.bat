@echo off
REM PersonaDock Launcher - Windows Batch
REM Starts the PersonaDock Streamlit application

echo.
echo ====================================
echo   PersonaDock Launcher
echo ====================================
echo.

REM Activate venv
echo [1/4] Activating virtual environment...
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
    echo [OK] Virtual environment activated
) else (
    echo [ERROR] Virtual environment not found!
    echo Please create it: python -m venv venv
    echo Then install deps: venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

REM Check Python
echo.
echo [2/4] Checking Python...
python --version
echo [OK] Python found

REM Check Ollama (optional)
echo.
echo [3/4] Checking Ollama...
curl -s http://127.0.0.1:11434/api/tags >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] Ollama not detected (you can start it later^)
    echo           To start: ollama serve
) else (
    echo [OK] Ollama is running
)

REM Create data directories
echo.
echo [4/4] Checking data directories...
if not exist "data" mkdir "data"
if not exist "data\personas" mkdir "data\personas"
if not exist "data\exports" mkdir "data\exports"
echo [OK] Data directories ready

REM Launch Streamlit
echo.
echo ====================================
echo   Starting PersonaDock...
echo ====================================
echo.
echo Opening browser at http://localhost:8501
echo Press Ctrl+C to stop the server
echo.

streamlit run src\main.py
