#!/bin/bash
# PersonaDock Launcher - Bash
# Starts the PersonaDock Streamlit application

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

echo -e "${CYAN}===================================="
echo "  🎭 PersonaDock Launcher"
echo -e "====================================${NC}"
echo ""

# Activate virtual environment
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo -e "${YELLOW}[1/4] Activating virtual environment...${NC}"
if [ -f "$SCRIPT_DIR/venv/bin/activate" ]; then
    source "$SCRIPT_DIR/venv/bin/activate"
    echo -e "${GREEN}✓ Virtual environment activated${NC}"
elif [ -f "$SCRIPT_DIR/venv/Scripts/activate" ]; then
    source "$SCRIPT_DIR/venv/Scripts/activate"
    echo -e "${GREEN}✓ Virtual environment activated${NC}"
else
    echo -e "${RED}✗ Virtual environment not found!${NC}"
    echo -e "${YELLOW}  Run the installer first:${NC}"
    echo -e "${CYAN}    bash install.sh${NC}"
    echo ""
    echo -e "${YELLOW}  Or manually:${NC}"
    echo -e "${CYAN}    python3 -m venv venv${NC}"
    echo -e "${CYAN}    source venv/bin/activate${NC}"
    echo -e "${CYAN}    pip install -r requirements.txt${NC}"
    exit 1
fi

# Check Python
echo ""
echo -e "${YELLOW}[2/4] Checking Python...${NC}"
VERSION=$(python --version 2>&1)
echo -e "${GREEN}✓ Found: $VERSION${NC}"

# Check Ollama (optional - don't block startup)
echo ""
echo -e "${YELLOW}[3/4] Checking Ollama...${NC}"
if curl -s http://127.0.0.1:11434/api/tags > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Ollama is running${NC}"
else
    echo -e "${YELLOW}⚠ Ollama not detected (you can start it later)${NC}"
    echo -e "  ${NC}To start Ollama: ${CYAN}ollama serve${NC}"
fi

# Ensure data directories exist
echo ""
echo -e "${YELLOW}[4/4] Checking data directories...${NC}"
mkdir -p data/personas
mkdir -p data/exports
echo -e "${GREEN}✓ Data directories ready${NC}"

# Launch Streamlit
echo ""
echo -e "${CYAN}===================================="
echo "  🚀 Starting PersonaDock..."
echo -e "====================================${NC}"
echo ""
echo -e "${GREEN}Opening browser at http://localhost:8501${NC}"
echo -e "${YELLOW}Press Ctrl+C to stop the server${NC}"
echo ""

streamlit run src/main.py
