#!/bin/bash
# Démarre l'interface et l'API sur les ports imposés sans interrompre un autre service.
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then echo "Python 3 est requis." >&2; exit 1; fi
if ! command -v lsof >/dev/null 2>&1; then echo "Impossible de vérifier les ports : lsof est requis." >&2; exit 1; fi
if [ ! -f .env ]; then cp .env.example .env; fi
set -a
source .env
set +a

API_HOST="${API_HOST:-127.0.0.1}"
API_PORT="${API_PORT:-8010}"
FRONTEND_PORT="${FRONTEND_PORT:-3010}"
REDIS_URL="${REDIS_URL:-redis://127.0.0.1:6380/0}"
if [ "$API_HOST" != "127.0.0.1" ] || [ "$API_PORT" != "8010" ] || [ "$FRONTEND_PORT" != "3010" ]; then
  echo "Configuration refusée : FastAPI doit utiliser 8010 et le frontend 3010." >&2
  exit 1
fi
export REDIS_URL

check_port() {
  local port="$1"
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN 2>/dev/null | tail -n +2 | grep -q .; then
    echo "Le port $port est déjà occupé. Aucun processus n'a été arrêté." >&2
    exit 1
  fi
}

# Vérifie tous les ports avant l'installation ou le démarrage d'un service.
check_port "$API_PORT"
check_port "$FRONTEND_PORT"

if [ ! -d .venv ]; then python3 -m venv .venv; fi
source .venv/bin/activate
python -m pip install -r requirements.txt

python3 -m http.server "$FRONTEND_PORT" --bind 127.0.0.1 --directory frontend &
FRONTEND_PID=$!
UVICORN_PID=""
cleanup() {
  # Ces PID proviennent uniquement des deux commandes démarrées par ce script.
  trap - EXIT INT TERM
  if [ -n "$UVICORN_PID" ]; then kill "$UVICORN_PID" 2>/dev/null || true; fi
  kill "$FRONTEND_PID" 2>/dev/null || true
  if [ -n "$UVICORN_PID" ]; then wait "$UVICORN_PID" 2>/dev/null || true; fi
  wait "$FRONTEND_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM
sleep 0.2
if ! kill -0 "$FRONTEND_PID" 2>/dev/null; then
  wait "$FRONTEND_PID" || true
  echo "Le frontend n'a pas pu démarrer sur le port $FRONTEND_PORT." >&2
  exit 1
fi

echo "Frontend : http://127.0.0.1:$FRONTEND_PORT"
echo "FastAPI : http://127.0.0.1:$API_PORT"
echo "Swagger : http://127.0.0.1:$API_PORT/docs"
echo "Redis : $REDIS_URL (facultatif)"
uvicorn backend.main:app --host "$API_HOST" --port "$API_PORT" &
UVICORN_PID=$!
wait "$UVICORN_PID"
