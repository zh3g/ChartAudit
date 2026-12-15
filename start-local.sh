#!/usr/bin/env bash
# ChartAudit local launcher for Linux / macOS.
# Mirrors start-local.ps1: build the frontend if needed, then run the server.
#
# Usage: ./start-local.sh [--port N] [--rebuild-frontend] [--backend-only]
set -euo pipefail

PORT="${CHARTAUDIT_PORT:-8872}"
REBUILD_FRONTEND=0
BACKEND_ONLY=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --port) PORT="$2"; shift 2 ;;
        --rebuild-frontend) REBUILD_FRONTEND=1; shift ;;
        --backend-only) BACKEND_ONLY=1; shift ;;
        -h|--help)
            echo "Usage: $0 [--port N] [--rebuild-frontend] [--backend-only]"
            exit 0 ;;
        *) echo "Unknown option: $1" >&2; exit 1 ;;
    esac
done

cd "$(dirname "$0")"

PYTHON=".venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
    echo "Create the project environment first:" >&2
    echo "  python3.12 -m venv .venv" >&2
    echo "  .venv/bin/python -m pip install -r backend/requirements.txt" >&2
    exit 1
fi

if [[ "$BACKEND_ONLY" -eq 0 && ( "$REBUILD_FRONTEND" -eq 1 || ! -f frontend/dist/index.html ) ]]; then
    if ! command -v npm >/dev/null 2>&1; then
        echo "Install Node.js 22+ (npm) on PATH, or use --backend-only." >&2
        exit 1
    fi
    pushd frontend >/dev/null
    if [[ "$REBUILD_FRONTEND" -eq 1 || ! -d node_modules ]]; then
        npm ci
    fi
    npm run build
    popd >/dev/null
fi

exec "$PYTHON" run_local.py --port "$PORT"