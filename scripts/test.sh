#!/usr/bin/env bash
# Автотесты бэкенда (66 тестов): ./scripts/test.sh
set -euo pipefail
cd "$(dirname "$0")/.."
PYBIN=".venv/bin/python"; [ -x "$PYBIN" ] || PYBIN="${PYTHON:-python3}"
cd backend && exec "../$PYBIN" -m pytest "$@" 2>/dev/null || exec "$PYBIN" -m pytest "$@"
