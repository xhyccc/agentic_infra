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
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR" || exit 1

# Run pytest
echo "${BLUE}Running pytest...${NC}"
echo ""

# Use a temporary file for results
TEST_RESULTS_FILE=$(mktemp)

# Run pytest and capture output to both console and file
# We use set +e here because pytest returns non-zero if tests fail, 
# but we want to process the output script.
set +e
python -m pytest tests/ -v --tb=short --color=yes 2>&1 | tee "$TEST_RESULTS_FILE"
PYTEST_EXIT_CODE=${PIPESTATUS[0]}
set -e

# Count results
PASSED=$(grep "PASSED" "$TEST_RESULTS_FILE" | wc -l | xargs)
FAILED=$(grep "FAILED" "$TEST_RESULTS_FILE" | wc -l | xargs)
ERROR_COUNT=$(grep "ERROR" "$TEST_RESULTS_FILE" | wc -l | xargs)

# Calculate total (approximate based on grep, pytest output is the source of truth)
TOTAL=$((PASSED + FAILED + ERROR_COUNT))

echo ""
echo "==================================================================="
echo "Test Summary"
echo "==================================================================="
echo ""

# Show table
printf "| %-30s | %-15s |\n" " Test Category" " Results"
echo "------------------------------|---------------|"

# Helper function to count passes in a directory
count_passes() {
    grep -E "$1/.*PASSED" "$TEST_RESULTS_FILE" | wc -l | xargs
}

# Unit tests
UNIT_PASSED=$(count_passes "tests/unit")
printf "  Unit Tests         | ${GREEN}%d passed${NC}\n" "$UNIT_PASSED"

# Integration tests
INT_PASSED=$(count_passes "tests/integration")
printf "  Integration Tests   | ${GREEN}%d passed${NC}\n" "$INT_PASSED"

# Infrastructure tests
INF_PASSED=$(count_passes "tests/infrastructure")
printf "  Infrastructure Tests | ${GREEN}%d passed${NC}\n" "$INF_PASSED"

# Benchmark tests
BENCH_PASSED=$(count_passes "tests/benchmarks")
printf "  Benchmark Tests    | ${GREEN}%d passed${NC}\n" "$BENCH_PASSED"

echo "------------------------------|---------------|"

# Total
printf "  TOTAL              | ${GREEN}%d passed${NC} (Check detailed output for failures)\n" "$PASSED"

# Success/fail message based on pytest exit code
if [ "$PYTEST_EXIT_CODE" -eq 0 ]; then
    echo ""
    printf "${GREEN}✓✓✓ ALL TESTS PASSED!${NC}\n"
else
    echo ""
    printf "${RED}✗✗✗ SOME TESTS FAILED (Exit Code: $PYTEST_EXIT_CODE)${NC}\n"
fi

echo ""
echo "To run specific test category:"
echo "  python -m pytest tests/unit/ -v        # Unit tests"
echo "  python -m pytest tests/integration/ -v    # Integration tests"
echo "  python -m pytest tests/infrastructure/ -v # Infrastructure tests"
echo "  python -m pytest tests/benchmarks/ -v   # Benchmark tests"
echo ""

# Clean up
rm -f "$TEST_RESULTS_FILE"

exit "$PYTEST_EXIT_CODE"
