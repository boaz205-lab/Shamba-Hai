#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"
PYTHON_BIN="$VENV_DIR/bin/python"
ENV_FILE="$BACKEND_DIR/.env"
ENV_EXAMPLE="$BACKEND_DIR/.env.example"

# 1. Check npm
if ! command -v npm >/dev/null 2>&1; then
  echo "Error: npm not found. Install Node.js 20+ and npm." >&2
  exit 1
fi

# 2. Check .venv
if [ ! -x "$PYTHON_BIN" ]; then
  SYS_PYTHON="$(command -v python3 || command -v python || true)"
  if [ -z "$SYS_PYTHON" ]; then
    echo "Error: Python 3 not found. Please install Python 3.10+." >&2
    exit 1
  fi
  echo "Creating virtual environment at $VENV_DIR ..."
  "$SYS_PYTHON" -m venv "$VENV_DIR"
  echo "Installing backend dependencies from requirements.txt ..."
  "$PYTHON_BIN" -m pip install --upgrade pip
  "$PYTHON_BIN" -m pip install -r "$BACKEND_DIR/requirements.txt"
fi

# 3. Check .env
if [ ! -f "$ENV_FILE" ]; then
  if [ -f "$ENV_EXAMPLE" ]; then
    echo "Creating $ENV_FILE from .env.example ..."
    cp "$ENV_EXAMPLE" "$ENV_FILE"
  else
    echo "Creating empty $ENV_FILE ..."
    touch "$ENV_FILE"
  fi
fi

# 4. Ensure frontend npm packages are installed
if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "Installing frontend dependencies in $FRONTEND_DIR ..."
  (cd "$FRONTEND_DIR" && npm install)
fi

BACKEND_PID=""
cleanup() {
  echo ""
  echo "Stopping Shamba Hai services..."
  if [ -n "$BACKEND_PID" ] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    kill "$BACKEND_PID" 2>/dev/null || true
    wait "$BACKEND_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

echo "Starting Shamba Hai backend on http://127.0.0.1:8000 ..."
(
  cd "$BACKEND_DIR"
  "$PYTHON_BIN" -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
) &
BACKEND_PID=$!

echo "Starting Shamba Hai frontend (Vite) ..."
cd "$FRONTEND_DIR"
npm run dev
