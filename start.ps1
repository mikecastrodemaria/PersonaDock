# PersonaDock Launcher - PowerShell
# Starts the PersonaDock Streamlit application

Write-Host "🎭 PersonaDock Launcher" -ForegroundColor Cyan
Write-Host "======================" -ForegroundColor Cyan
Write-Host ""

# Activate virtual environment
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
$venvActivate = Join-Path $PSScriptRoot "venv\Scripts\Activate.ps1"
if (Test-Path $venvActivate) {
    & $venvActivate
    Write-Host "✓ Virtual environment activated" -ForegroundColor Green
} else {
    Write-Host "✗ Virtual environment not found!" -ForegroundColor Red
    Write-Host "  Create it: python -m venv venv" -ForegroundColor Yellow
    Write-Host "  Then: venv\Scripts\pip install -r requirements.txt" -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

# Check Python
Write-Host ""
Write-Host "Checking Python..." -ForegroundColor Yellow
$version = python --version 2>&1
Write-Host "✓ Found: $version" -ForegroundColor Green

# Check Ollama (optional - don't block startup)
Write-Host ""
Write-Host "Checking Ollama..." -ForegroundColor Yellow
try {
    $ollamaResponse = Invoke-WebRequest -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 -ErrorAction SilentlyContinue
    Write-Host "✓ Ollama is running" -ForegroundColor Green
} catch {
    Write-Host "⚠ Ollama not detected (you can start it later)" -ForegroundColor Yellow
    Write-Host "  To start Ollama: ollama serve" -ForegroundColor DarkGray
}

# Ensure data directories exist
Write-Host ""
Write-Host "Checking data directories..." -ForegroundColor Yellow
$dataDir = Join-Path $PSScriptRoot "data"
$personasDir = Join-Path $dataDir "personas"
$exportsDir = Join-Path $dataDir "exports"

if (-not (Test-Path $dataDir)) { New-Item -ItemType Directory -Path $dataDir | Out-Null }
if (-not (Test-Path $personasDir)) { New-Item -ItemType Directory -Path $personasDir | Out-Null }
if (-not (Test-Path $exportsDir)) { New-Item -ItemType Directory -Path $exportsDir | Out-Null }
Write-Host "✓ Data directories ready" -ForegroundColor Green

# Launch Streamlit
Write-Host ""
Write-Host "🚀 Starting PersonaDock..." -ForegroundColor Cyan
Write-Host ""
Write-Host "Opening browser at http://localhost:8501" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Yellow
Write-Host ""

$mainPath = Join-Path $PSScriptRoot "src\main.py"
streamlit run $mainPath
