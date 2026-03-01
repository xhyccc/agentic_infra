#!/usr/bin/env bash
# Run all tests and show summary.

set -e

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo ""
echo "==================================================================="
echo "Agentic AI Framework - Running All Tests"
echo "==================================================================="
echo ""

# Directory
PROJECT_DIR="/Users/haoyi/Desktop/agentic_infra"
cd "$PROJECT_DIR" || exit 1

# Run pytest
echo "${BLUE}Running pytest...${NC}"
echo ""

python -m pytest tests/ -v --tb=no --color=no 2>&1 | tee /tmp/test_results.txt

# Count results
PASSED=$(grep "PASSED" /tmp/test_results.txt | wc -l || echo 0)
FAILED=$(grep "FAILED" /tmp/test_results.txt | wc -l || echo 0)
ERROR_COUNT=$(grep "ERROR" /tmp/test_results.txt | wc -l || echo 0)

# Ensure counts are numbers
PASSED=${PASSED:-0}
FAILED=${FAILED:-0}
ERROR_COUNT=${ERROR_COUNT:-0}

TOTAL=$((PASSED + FAILED + ERROR_COUNT))

echo ""
echo "==================================================================="
echo "Test Summary"
echo "==================================================================="
echo ""

# Show table
printf "| %-30s | %-15s |\n"
echo " Test Category |  Results      |"
echo "------------------------------|---------------|"

# Unit tests
UNIT_PASSED=$(grep -E "tests/unit/.*PASSED" /tmp/test_results.txt | wc -l | xargs)
printf "  Unit Tests         | ${GREEN}%d passed${NC}\n" "$UNIT_PASSED"

# Integration tests
INT_PASSED=$(grep -E "tests/integration/.*PASSED" /tmp/test_results.txt | wc -l | xargs)
printf "  Integration Tests   | ${GREEN}%d passed${NC}\n" "$INT_PASSED"

# Infrastructure tests
INF_PASSED=$(grep -E "tests/infrastructure/.*PASSED" /tmp/test_results.txt | wc -l | xargs)
printf "  Infrastructure Tests | ${GREEN}%d passed${NC}\n" "$INF_PASSED"

# Benchmark tests
BENCH_PASSED=$(grep -E "tests/benchmarks/.*PASSED" /tmp/test_results.txt | wc -l | xargs)
printf "  Benchmark Tests    | ${GREEN}%d passed${NC}\n" "$BENCH_PASSED"

echo "------------------------------|---------------|"

# Total
printf "  TOTAL              | ${GREEN}%d/%d passed${NC}\n" "$PASSED" "$TOTAL"

# Success/fail message
if [ "$FAILED" -eq 0 ] && [ "$ERROR_COUNT" -eq 0 ]; then
    echo ""
    printf "${GREEN}✓✓✓ ALL TESTS PASSED!${NC}\n"
else
    echo ""
    printf "${RED}✗✗✗ SOME TESTS FAILED${NC}\n"
fi

echo ""
echo "To run specific test category:"
echo "  python -m pytest tests/unit/ -v        # Unit tests"
echo "  python -m pytest tests/integration/ -v    # Integration tests"
echo "  python -m pytest tests/infrastructure/ -v # Infrastructure tests"
echo "  python -m pytest tests/benchmarks/ -v   # Benchmark tests"
echo ""
echo "To run specific test file:"
echo "  python -m pytest tests/unit/test_domain.py::TestAgent -v"
echo ""

# Clean up
rm -f /tmp/test_results.txt

exit 0
