#!/usr/bin/env bash
# PriceSync: запуск одной командой (Linux / macOS / WSL / Git Bash).
#   ./scripts/run.sh           — установить зависимости (один раз) и запустить на http://localhost:8000
#   ./scripts/run.sh --build   — дополнительно пересобрать фронтенд (нужен Node.js 18+)
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="${PYTHON:-python3}"
VENV="$ROOT/.venv"

if [ ! -x "$VENV/bin/python" ]; then
  echo "→ Создаю виртуальное окружение .venv"
  "$PY" -m venv "$VENV"
fi
if [ ! -f "$VENV/.deps-ok" ] || [ backend/requirements.txt -nt "$VENV/.deps-ok" ]; then
  echo "→ Устанавливаю зависимости Python"
  "$VENV/bin/pip" install -q --upgrade pip
  "$VENV/bin/pip" install -q -r backend/requirements-dev.txt
  touch "$VENV/.deps-ok"
fi

if [ "${1:-}" = "--build" ] || [ ! -f backend/app/web/index.html ]; then
  echo "→ Собираю фронтенд"
  (cd frontend && npm install --no-audit --no-fund && npm run build)
fi

[ -f .env ] && set -a && . ./.env && set +a
PORT="${PORT:-8000}"
echo ""
echo "  PriceSync запущен:  http://localhost:$PORT"
echo "  Логин / пароль:     ${ADMIN_LOGIN:-admin} / ${ADMIN_PASSWORD:-admin123}"
echo "  API-документация:   http://localhost:$PORT/docs"
echo "  Остановить:         Ctrl+C"
echo ""
cd backend
exec "$VENV/bin/python" -m uvicorn app.main:app --host "${HOST:-0.0.0.0}" --port "$PORT"
