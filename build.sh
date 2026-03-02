#!/usr/bin/env bash
# Build script for Agentic AI Framework
# Sets up environment and verifies project is ready for development/testing

set -e

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo ""
echo "==================================================================="
echo "Agentic AI Framework - Build"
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

# Step 1: Create directories
echo "${BLUE}[1/4]${NC} Creating directories..."
mkdir -p tests/standalone
echo "  ${GREEN}✓ Directories created${NC}"
echo ""

# Step 2: Check Python
echo "${BLUE}[2/4]${NC} Checking Python version..."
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

# Step 3: Install dependencies
echo "${BLUE}[3/4]${NC} Installing dependencies..."
if [ -f "pyproject.toml" ]; then
    pip install -e . 2>&1 | tail -3
    echo "  ${GREEN}✓ Dependencies installed${NC}"
else
    echo "  ${RED}✗ pyproject.toml not found${NC}"
    exit 1
fi
echo ""

# Step 4: Verify key modules
echo "${BLUE}[4/4]${NC} Verifying key modules..."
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
echo "Build Summary"
echo "==================================================================="
echo ""
echo "  ${GREEN}✓ Build completed successfully!${NC}"
echo ""
echo "Project is ready for development and testing."
echo ""
echo "Next steps:"
echo "  ${YELLOW}./run_all_tests.sh${NC}           # Run all tests"
echo "  ${YELLOW}python -m pytest tests/ -v${NC}  # Run tests with verbose output"
echo "  ${YELLOW}python -m pytest tests/unit/ -v${NC}  # Run unit tests only"
echo ""
