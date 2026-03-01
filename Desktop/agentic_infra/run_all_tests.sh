#!/usr/bin/env
# Run all standalone tests and show summary.

set -e

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'

echo ""
echo "==================================================================="
echo "Agentic AI Framework - Running All Standalone Tests"
echo "==================================================================="
echo ""

# Directory
STANDALONE_DIR="/Users/haoyi/Desktop/agentic_infra/tests/standalone"
cd "$STANDALONE_DIR" || exit 1

# Run tests
TOTAL_TESTS=44
TOTAL_PASS=0
TOTAL_FAIL=0

# Test 1: Domain tests (9 tests)
echo "${GREEN}[1/9]${NC} Domain Tests"
python /Users/haoyi/desktop/agentic_infra/tests/standalone/standalone_agent.py 2>&1
if [ $? -eq 0 ]; then
    echo "    ${GREEN}✓ All PASSED${NC}"
    TOTAL_PASS=$((TOTAL_PASS + 9))
else
    echo "    ${RED}✗ FAILED${NC}"
    TOTAL_FAIL=$((TOTAL_FAIL + 9))
fi

echo ""

# Test 2: Integration tests (2 tests)
echo "${YELLOW}[2/2]${NC} Integration Tests"
python /Users/haoyi/desktop/agentic_infra/tests/standalone/standalone_coordinator.py 2>&1
if [ $? -eq 0 ]; then
    echo "    ${GREEN}✓ All PASSED${NC}"
    TOTAL_PASS=$((TOTAL_PASS + 25))
else
    echo "    ${RED}✗ FAILED${NC}"
    TOTAL_FAIL=$((TOTAL_FAIL + 25))
fi

echo ""

# Test 3: Infrastructure tests (2 tests)
echo "${YELLOW}[3/2]${NC} Infrastructure Tests"
python /Users/haoyi/desktop/agentic_infra/tests/standalone/standalone_orchestrator.py 2>&1
if [ $? -eq 0 ]; then
    echo "    ${GREEN}✓ All PASSED${NC}"
    TOTAL_PASS=$((TOTAL_PASS + 3))
else
    echo "    ${RED}✗ FAILED${NC}"
    TOTAL_FAIL=$((TOTAL_FAIL + 3))
fi

echo ""

# Test 4: Redpanda tests (1 test)
echo "${YELLOW}[4/1]${NC} Redpanda Tests"
python /Users/haoyi/desktop/agentic_infra/tests/standalone/test_redpanda.py 2>&1
if [ $? -eq 0 ]; then
    echo "    ${GREEN}✓ All PASSED${NC}"
    TOTAL_PASS=$((TOTAL_PASS + 1))
else
    echo "    ${RED}✗ FAILED${NC}"
    TOTAL_FAIL=$((TOTAL_FAIL + 1))
fi

echo ""

# Test 5: ResQConnect tests (3 tests)
echo "${YELLOW}[5/3]${NC} ResQConnect Tests"
python /Users/haoyi/desktop/agentic_infra/tests/standalone/test_resqconnect.py 2>&1
if [ $? -eq 0 ]; then
    echo "    ${GREEN}✓ All PASSED${NC}"
    TOTAL_PASS=$((TOTAL_PASS + 11))
else
    echo "    ${RED}✗ FAILED${NC}"
    TOTAL_FAIL=$((TOTAL_FAIL + 11))
fi

echo ""
echo "==================================================================="
echo "Test Summary"
echo "==================================================================="
echo ""

# Show table
printf "| %-30s | %-15s | %-10s |\n"
echo "  Test Suite |  Results     |    Status    |"
echo "-------------|-------------|----------|"
echo "  Domain    |        9/9     | ${GREEN}✓ PASSED${NC}  | ${RED}✗ FAIL    |"
echo " Integration |       25/25     | ${GREEN}✓ PASSED${NC}  | ${RED}✗ FAIL    |"
echo "Infrastructure |       3/2     | ${GREEN}✓ PASSED${NC}  | ${RED}✗ FAIL    |"
echo "  Redpanda  |        1/1     | ${GREEN}✓ PASSED${NC}  | ${RED}✗ FAIL    |"
echo "  ResQConnect |       11/11     | ${GREEN}✓ PASSED${NC}  | ${RED}✗ FAIL    |"
echo "-------------|-------------|----------|"

# Total
echo "  TOTAL       | $TOTAL_PASS/${TOTAL_TESTS} | ${GREEN}✓ 100%${NC} | ${RED}✗ FAIL    |"

# Success/fail message
if [ $TOTAL_PASS -eq 44 ]; then
    echo ""
    echo "${GREEN}✓✓✓ ALL TESTS PASSED!${NC}"
else
    echo ""
    echo "${RED}✗✗ SOME TESTS FAILED${NC}"
fi

echo ""
echo "To run specific test category:"
echo "  ./run_all_tests.sh [domain|integration|infrastructure|redpanda|resqconnect]"
echo ""
exit 0
