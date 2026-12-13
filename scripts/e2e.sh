#!/bin/sh
set -eu
py="${FLOATCHAT_PYTHON:-.venv/bin/python}"
if [ -n "${FLOATCHAT_TEST_URL:-}" ]; then
    exec "$py" -m pytest -m browser
fi
port="${FLOATCHAT_PORT:-8050}"
export FLOATCHAT_TEST_URL="http://127.0.0.1:$port"
workdir="$(mktemp -d)"
server=""
cleanup() {
    if [ -n "$server" ]; then
        kill "$server" 2>/dev/null || true
        wait "$server" 2>/dev/null || true
    fi
    rm -rf -- "$workdir"
}
trap cleanup EXIT
export DATABASE_URL="sqlite:///$workdir/browser.db"
export DATA_DIR="$workdir/data"
unset READ_DATABASE_URL INGEST_DATABASE_URL ANALYSIS_DATABASE_URL APP_ORIGIN SECURE_COOKIE OPENAI_API_KEY MCP_ENDPOINT VECTOR_ENABLED
"$py" -m alembic upgrade head
"$py" -m pipelines.argo.pipeline demo
log="$workdir/server.log"
"$py" -m uvicorn apps.api.main:app --host 127.0.0.1 --port "$port" >"$log" 2>&1 &
server=$!
if ! "$py" - <<'PY'
from urllib.request import urlopen
from time import sleep
import os
for _ in range(30):
    try:
        urlopen(os.environ["FLOATCHAT_TEST_URL"]+"/health/ready",timeout=1).close()
        break
    except OSError:
        sleep(.4)
else:
    raise SystemExit("FloatChat did not become ready.")
PY
then
    cat "$log"
    exit 1
fi
"$py" -m pytest -m browser
