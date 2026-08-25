#!/usr/bin/env bash
# Bioma Project - Test Runner
# Ejecuta tests de backend y frontend

set -e

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"

echo "========================================"
echo "Bioma Project - Test Suite"
echo "========================================"

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

run_backend_tests() {
    echo -e "\n${YELLOW}Running Backend Tests...${NC}"
    cd "$BACKEND_DIR"
    
    # Check if pgvector container is running
    if ! docker ps --format '{{.Names}}' | grep -q "bioma-pgvector"; then
        echo -e "${YELLOW}Starting pgvector container...${NC}"
        docker run --rm -d --name bioma-pgvector -p 5433:5432 pgvector/pgvector:pg16
        sleep 3
    fi
    
    # Full async test suite (pytest-asyncio session-scoped loops)
    if python -m pytest --tb=short; then
        echo -e "${GREEN}Backend tests PASSED${NC}"
        return 0
    else
        echo -e "${RED}Backend tests FAILED${NC}"
        return 1
    fi
}

run_frontend_tests() {
    echo -e "\n${YELLOW}Running Frontend Type Check...${NC}"
    cd "$FRONTEND_DIR"
    
    if ./node_modules/.bin/tsc --noEmit --project tsconfig.json; then
        echo -e "${GREEN}Frontend type check PASSED${NC}"
        return 0
    else
        echo -e "${RED}Frontend type check FAILED${NC}"
        return 1
    fi
}

run_lint() {
    echo -e "\n${YELLOW}Running Lint...${NC}"
    cd "$BACKEND_DIR"
    
    # Check Python syntax
    if python -m py_compile app/api/main.py app/api/routes/auth.py app/api/routes/avistamientos.py app/api/routes/copilot.py app/api/schemas.py; then
        echo -e "${GREEN}Python syntax OK${NC}"
    else
        echo -e "${RED}Python syntax FAILED${NC}"
        return 1
    fi
}

main() {
    local exit_code=0
    
    run_lint || exit_code=1
    run_backend_tests || exit_code=1
    run_frontend_tests || exit_code=1
    
    echo -e "\n========================================"
    if [ $exit_code -eq 0 ]; then
        echo -e "${GREEN}All tests PASSED${NC}"
    else
        echo -e "${RED}Some tests FAILED${NC}"
    fi
    echo "========================================"
    
    exit $exit_code
}

main "$@"