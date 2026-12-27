#!/usr/bin/env bash
set -euo pipefail

# Start PocketBase (static UI + DB) and the FastAPI AI sidecar together.
# Paths below are anchored to this script's directory so you can run it from anywhere.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AI_DIR="$SCRIPT_DIR/FastAPI_services"

POCKETBASE_DIR="${POCKETBASE_DIR:-$SCRIPT_DIR/PocketBase}"
POCKETBASE_HOST="${POCKETBASE_HOST:-127.0.0.1}"
POCKETBASE_PORT="${POCKETBASE_PORT:-8090}"
AI_SERVICE_HOST="${AI_SERVICE_HOST:-127.0.0.1}"
AI_SERVICE_PORT="${AI_SERVICE_PORT:-8001}"
POCKETBASE_URL="${POCKETBASE_URL:-http://${POCKETBASE_HOST}:${POCKETBASE_PORT}}"

# Local settings live only in gitignored .env. .env.example is a template.
source_env_file() {
    local path="$1"
    if [[ -f "$path" ]]; then
        set -a
        # shellcheck disable=SC1090
        source "$path"
        set +a
    fi
}
ENV_FILE="$SCRIPT_DIR/.env"
source_env_file "$ENV_FILE"

# Re-apply defaults in case .env cleared them, and strip accidental CR / quotes.
strip_env() {
    local v="${1-}"
    v="${v//$'\r'/}"
    v="${v#\"}" ; v="${v%\"}"
    v="${v#\'}" ; v="${v%\'}"
    printf '%s' "$v"
}

POCKETBASE_HOST="$(strip_env "${POCKETBASE_HOST:-127.0.0.1}")"
POCKETBASE_PORT="$(strip_env "${POCKETBASE_PORT:-8090}")"
AI_SERVICE_HOST="$(strip_env "${AI_SERVICE_HOST:-127.0.0.1}")"
AI_SERVICE_PORT="$(strip_env "${AI_SERVICE_PORT:-8001}")"
POCKETBASE_DIR="$(strip_env "${POCKETBASE_DIR:-$SCRIPT_DIR/PocketBase}")"
if [[ "$POCKETBASE_DIR" != /* ]]; then
    POCKETBASE_DIR="$SCRIPT_DIR/$POCKETBASE_DIR"
fi
POCKETBASE_URL="$(strip_env "${POCKETBASE_URL:-http://${POCKETBASE_HOST}:${POCKETBASE_PORT}}")"
POCKETBASE_URL="${POCKETBASE_URL%/}"
export POCKETBASE_URL
export POCKETBASE_HOST
export POCKETBASE_PORT
export AI_SERVICE_HOST
export AI_SERVICE_PORT
export OPENROUTER_API_KEY="$(strip_env "${OPENROUTER_API_KEY:-}")"
export OPENROUTER_MODEL="$(strip_env "${OPENROUTER_MODEL:-}")"
export OPENROUTER_EMBEDDING_MODEL="$(strip_env "${OPENROUTER_EMBEDDING_MODEL:-}")"
if [[ -z "$OPENROUTER_API_KEY" ]]; then
    echo "Warning: OPENROUTER_API_KEY is not set; online chat and embeddings will be unavailable." >&2
fi

# Tell the browser which port the FastAPI AI service uses, so no port is
# hardcoded in the frontend JS. The host always follows the page's hostname.
mkdir -p "$SCRIPT_DIR/pb_public"
printf 'window.AI_SERVICE_URL = window.AI_SERVICE_URL || (window.location.protocol + "//" + window.location.hostname + ":%s");\n' "$AI_SERVICE_PORT" > "$SCRIPT_DIR/pb_public/app-config.js"

# Only export optional llama settings when non-empty so Python defaults still apply.
# (Exporting "" makes os.getenv return empty string and breaks int()/float().)
export_if_set() {
    local name="$1"
    local value
    value="$(strip_env "${!name:-}")"
    if [[ -n "$value" ]]; then
        export "$name=$value"
    else
        unset "$name" 2>/dev/null || true
    fi
}
export_if_set LLAMA_SERVER_BIN
export_if_set LLAMA_SERVER_HOST
export_if_set LLAMA_SERVER_PORT
export_if_set LLAMA_START_TIMEOUT_SEC
export_if_set LLAMA_REQUEST_TIMEOUT_SEC
export_if_set LLAMA_TEMPERATURE
export_if_set LLAMA_MAX_TOKENS

POCKETBASE_BIN="$POCKETBASE_DIR/pocketbase"
if [[ ! -x "$POCKETBASE_BIN" ]]; then
    echo "Error: PocketBase executable not found at $POCKETBASE_BIN" >&2
    echo "Set POCKETBASE_DIR to your install path, e.g.:" >&2
    echo '  POCKETBASE_DIR="/path/to/pocketbase_dir" ./start_pocketbase_app.sh' >&2
    exit 1
fi

if [[ ! -f "$AI_DIR/main.py" ]]; then
    echo "Error: FastAPI service not found at $AI_DIR/main.py" >&2
    exit 1
fi

PYTHON_BIN="$(strip_env "${PYTHON_BIN:-}")"
if [[ -z "$PYTHON_BIN" ]]; then
    if [[ -x "$AI_DIR/.venv/bin/python" ]]; then
        PYTHON_BIN="$AI_DIR/.venv/bin/python"
    elif [[ -x "$SCRIPT_DIR/.venv/bin/python" ]]; then
        PYTHON_BIN="$SCRIPT_DIR/.venv/bin/python"
    else
        echo "Error: no project Python environment found." >&2
        echo "From FastAPI_services, run:" >&2
        echo "  python3 -m venv .venv" >&2
        echo "  source .venv/bin/activate" >&2
        echo "  uv pip install -r requirements.txt" >&2
        exit 1
    fi
fi
if ! "$PYTHON_BIN" -c "import uvicorn" >/dev/null 2>&1; then
    echo "Error: $PYTHON_BIN has no uvicorn." >&2
    echo "From FastAPI_services, run: uv pip install -r requirements.txt" >&2
    exit 1
fi

PB_PID=""
AI_PID=""

cleanup() {
    echo
    echo "Stopping..."
    if [[ -n "$AI_PID" ]] && kill -0 "$AI_PID" 2>/dev/null; then
        kill "$AI_PID" 2>/dev/null || true
        wait "$AI_PID" 2>/dev/null || true
    fi
    if [[ -n "$PB_PID" ]] && kill -0 "$PB_PID" 2>/dev/null; then
        kill "$PB_PID" 2>/dev/null || true
        wait "$PB_PID" 2>/dev/null || true
    fi
    echo "Stopped."
}
trap cleanup EXIT INT TERM

echo "Starting PocketBase on ${POCKETBASE_HOST}:${POCKETBASE_PORT} (web app: $SCRIPT_DIR)"
echo "Database: $POCKETBASE_DIR/pb_data (default --dir)"
(
    cd "$POCKETBASE_DIR"
    exec "$POCKETBASE_BIN" serve \
        --http="${POCKETBASE_HOST}:${POCKETBASE_PORT}" \
        --publicDir="$SCRIPT_DIR/pb_public" \
        --hooksDir="$SCRIPT_DIR/pb_hooks" \
        --hooksWatch=true
) &
PB_PID=$!

echo -n "Waiting for PocketBase health at ${POCKETBASE_URL}/api/health"
READY=0
for _ in $(seq 1 60); do
    if curl -sf "${POCKETBASE_URL}/api/health" >/dev/null 2>&1; then
        echo " — ok"
        READY=1
        break
    fi
    if ! kill -0 "$PB_PID" 2>/dev/null; then
        echo
        echo "Error: PocketBase exited before becoming healthy." >&2
        exit 1
    fi
    echo -n "."
    sleep 0.5
done
if [[ "$READY" -ne 1 ]]; then
    echo
    echo "Error: PocketBase did not become healthy in time." >&2
    echo "Tried: ${POCKETBASE_URL}/api/health" >&2
    echo "Last curl output:" >&2
    curl -sS -m 3 "${POCKETBASE_URL}/api/health" >&2 || true
    echo >&2
    exit 1
fi

echo "Starting FastAPI AI service on http://${AI_SERVICE_HOST}:${AI_SERVICE_PORT}"
(
    cd "$AI_DIR"
    export PYTHONPATH="$AI_DIR${PYTHONPATH:+:$PYTHONPATH}"
    exec "$PYTHON_BIN" -m uvicorn main:app \
        --host "$AI_SERVICE_HOST" \
        --port "$AI_SERVICE_PORT"
) &
AI_PID=$!

echo
echo "Open:  $POCKETBASE_URL/"
echo "AI:    http://${AI_SERVICE_HOST}:${AI_SERVICE_PORT}/health"
echo "Press Ctrl+C to stop both."
echo

# If either child exits, stop the other and exit with that status.
wait -n "$PB_PID" "$AI_PID"
EXIT_CODE=$?
exit "$EXIT_CODE"
