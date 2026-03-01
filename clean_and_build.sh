#!/usr/bin/env bash
# Clean and Rebuild script for Agentic AI Framework
# Removes all compiled files, caches, and rebuilds from scratch

set -e

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

echo ""
echo "==================================================================="
echo "Agentic AI Framework - Clean and Rebuild"
echo "==================================================================="
echo ""

# Directory
PROJECT_DIR="/Users/haoyi/Desktop/agentic_infra"
cd "$PROJECT_DIR" || exit 1

# Configuration
echo "Configuration:"
echo "  LLM Provider: zhipu"
echo "  LLM Model: glm-4.7"
echo "  Input Tokens: 100,000 (100K)"
echo "  Output Tokens: 50,000 (50K)"
echo ""

# Warning
echo "${YELLOW}⚠️  This will remove all compiled files and caches!${NC}"
echo ""
read -p "Continue? (y/N): " -n 1 -r
echo ""

if [[ ! "$REPLY" =~ ^[Yy]$ ]]; then
    echo "${RED}✗ Clean and rebuild cancelled${NC}"
    exit 0
fi

echo ""
echo "==================================================================="
echo "${BLUE}Cleaning...${NC}"
echo "==================================================================="
echo ""

# Step 1: Remove Python cache
echo "${CYAN}[1/6]${NC} Removing Python cache..."
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find . -type f -name "*.pyc" -delete 2>/dev/null || true
find . -type f -name "*.pyo" -delete 2>/dev/null || true
echo "  ${GREEN}✓ Python cache removed${NC}"
echo ""

# Step 2: Remove pytest cache
echo "${CYAN}[2/6]${NC} Removing pytest cache..."
rm -rf .pytest_cache 2>/dev/null || true
echo "  ${GREEN}✓ Pytest cache removed${NC}"
echo ""

# Step 3: Remove mypy cache
echo "${CYAN}[3/6]${NC} Removing mypy cache..."
rm -rf .mypy_cache 2>/dev/null || true
rm -rf .dmypy.json 2>/dev/null || true
echo "  ${GREEN}✓ Mypy cache removed${NC}"
echo ""

# Step 4: Remove coverage data
echo "${CYAN}[4/6]${NC} Removing coverage data..."
rm -rf .coverage 2>/dev/null || true
rm -rf htmlcov 2>/dev/null || true
rm -rf coverage.xml 2>/dev/null || true
echo "  ${GREEN}✓ Coverage data removed${NC}"
echo ""

# Step 5: Remove build artifacts
echo "${CYAN}[5/6]${NC} Removing build artifacts..."
rm -rf build/ 2>/dev/null || true
rm -rf dist/ 2>/dev/null || true
rm -rf *.egg-info 2>/dev/null || true
rm -rf .eggs 2>/dev/null || true
echo "  ${GREEN}✓ Build artifacts removed${NC}"
echo ""

# Step 6: Remove IDE cache
echo "${CYAN}[6/6]${NC} Removing IDE cache..."
rm -rf .idea/ 2>/dev/null || true
rm -rf .vscode/ 2>/dev/null || true
rm -rf *.swp 2>/dev/null || true
rm -rf *.swo 2>/dev/null || true
echo "  ${GREEN}✓ IDE cache removed${NC}"
echo ""

# Step 7: Remove log files
echo "${CYAN}[7/6]${NC} Removing log files..."
find . -name "*.log" -delete 2>/dev/null || true
rm -rf logs/ 2>/dev/null || true
echo "  ${GREEN}✓ Log files removed${NC}"
echo ""

# Step 8: Check for virtual environment
echo ""
echo "==================================================================="
echo "${BLUE}Rebuilding...${NC}"
echo "==================================================================="
echo ""

echo "${CYAN}[8/8]${NC} Virtual environment..."
if [ -d "venv" ]; then
    echo "  ${YELLOW}Found venv/ directory${NC}"
    read -p "Remove venv? (y/N): " -n 1 -r
    if [[ "$REPLY" =~ ^[Yy]$ ]]; then
        echo "  ${RED}Removing venv/...${NC}"
        rm -rf venv/
        echo "  ${GREEN}✓ venv/ removed${NC}"
    else
        echo "  ${YELLOW}Keeping venv/${NC}"
    fi
elif [ -d ".venv" ]; then
    echo "  ${YELLOW}Found .venv directory${NC}"
    read -p "Remove .venv? (y/N): " -n 1 -r
    if [[ "$REPLY" =~ ^[Yy]$ ]]; then
        echo "  ${RED}Removing .venv...${NC}"
        rm -rf .venv/
        echo "  ${GREEN}✓ .venv removed${NC}"
    else
        echo "  ${YELLOW}Keeping .venv${NC}"
    fi
else
    echo "  ${GREEN}✓ No virtual environment found${NC}"
fi
echo ""

# Step 9: Create directories
echo "${CYAN}[9/11]${NC} Creating directories..."
mkdir -p tests/standalone
echo "  ${GREEN}✓ Directories created${NC}"
echo ""

# Step 10: Check Python
echo "${CYAN}[10/11]${NC} Checking Python version..."
PYTHON_VERSION=$(python --version 2>&1 | awk '{print $2}')
echo "  ${GREEN}Python: ${PYTHON_VERSION}${NC}"

# Check minimum version
PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d. -f1)
PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d. -f2)

if [ "$PYTHON_MAJOR" -lt 3 ] || ([ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -lt 8 ]); then
    echo "  ${RED}✗ Python 3.8+ required${NC}"
    exit 1
else
    echo "  ${GREEN}✓ Python version OK${NC}"
fi
echo ""

# Step 11: Fresh dependency install
echo "${CYAN}[11/11]${NC} Installing dependencies (fresh install)..."
if [ -f "pyproject.toml" ]; then
    pip uninstall -y $(basename $(pwd)) 2>/dev/null || true
    pip install -e . 2>&1 | tail -3
    echo "  ${GREEN}✓ Dependencies installed${NC}"
else
    echo "  ${RED}✗ pyproject.toml not found${NC}"
    exit 1
fi
echo ""

# Step 12: Verify key modules
echo "${CYAN}[12/12]${NC} Verifying key modules..."
REQUIRED_MODULES=("pytest" "asyncio" "dataclasses" "uuid")

ALL_MODULES_OK=true
for module in "${REQUIRED_MODULES[@]}"; do
    if python -c "import $module" 2>/dev/null; then
        echo "  ${GREEN}✓ $module${NC}"
    else
        echo "  ${RED}✗ $module missing${NC}"
        ALL_MODULES_OK=false
    fi
done

if [ "$ALL_MODULES_OK" = false ]; then
    echo ""
    echo "${RED}✗ Some required modules are missing${NC}"
    exit 1
fi
echo ""

# Summary
echo "==================================================================="
echo "Clean and Rebuild Summary"
echo "==================================================================="
echo ""
echo "  ${GREEN}✓ Clean completed successfully!${NC}"
echo "  ${GREEN}✓ Rebuild completed successfully!${NC}"
echo ""
echo "Project is ready for development and testing."
echo ""
echo "Removed:"
echo "  - Python cache (__pycache__, *.pyc, *.pyo)"
echo "  - Pytest cache (.pytest_cache)"
echo "  - Mypy cache (.mypy_cache, .dmypy.json)"
echo "  - Coverage data (.coverage, htmlcov, coverage.xml)"
echo "  - Build artifacts (build/, dist/, *.egg-info, .eggs)"
echo "  - IDE cache (.idea/, .vscode/)"
echo "  - Log files (*.log, logs/)"
echo ""
echo "Next steps:"
echo "  ${YELLOW}./test_all.sh${NC}              # Run all tests"
echo "  ${YELLOW}python -m pytest tests/ -v${NC}  # Run tests with verbose output"
echo "  ${YELLOW}python -m pytest tests/unit/ -v${NC}  # Run unit tests only"
echo ""
