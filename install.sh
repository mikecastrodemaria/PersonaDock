#!/bin/bash
# PersonaDock Installer - Bash
# Creates virtual environment and installs dependencies

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${CYAN}===================================="
echo "  PersonaDock Installer"
echo -e "====================================${NC}"
echo ""

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Check Python installation
echo -e "${YELLOW}[1/3] Checking Python...${NC}"
PYTHON_CMD=""

for cmd in python3 python; do
    if command -v $cmd &> /dev/null; then
        VERSION=$($cmd --version 2>&1)
        if [[ $? -eq 0 ]]; then
            PYTHON_CMD=$cmd
            echo -e "${GREEN}✓ Found: $VERSION${NC}"
            break
        fi
    fi
done

if [ -z "$PYTHON_CMD" ]; then
    echo -e "${RED}✗ Python not found! Please install Python 3.11+${NC}"
    exit 1
fi

# Create virtual environment
echo ""
echo -e "${YELLOW}[2/3] Creating virtual environment...${NC}"
if [ -d "venv" ]; then
    echo -e "${YELLOW}⚠ Existing virtual environment found — recreating to ensure clean state...${NC}"
    rm -rf venv
fi
$PYTHON_CMD -m venv venv
if [ $? -ne 0 ]; then
    echo -e "${RED}✗ Failed to create virtual environment!${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Virtual environment created${NC}"

# Activate and install dependencies
echo ""
echo -e "${YELLOW}[3/3] Installing dependencies...${NC}"
if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
elif [ -f "venv/Scripts/activate" ]; then
    source venv/Scripts/activate
fi

pip install -r requirements.txt
if [ $? -ne 0 ]; then
    echo -e "${RED}✗ Failed to install dependencies!${NC}"
    exit 1
fi

echo ""
echo -e "${CYAN}===================================="
echo "  Installation complete!"
echo -e "====================================${NC}"
echo ""
echo -e "${GREEN}To start PersonaDock, run: ./start.sh${NC}"
