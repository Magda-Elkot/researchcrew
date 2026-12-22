#!/usr/bin/env bash
# One day of the Phase 6 eval (DECISIONS #109): start what the eval needs, run `make eval` until
# Groq's daily limit stops it, keep a dated log. Meant for cron, once a day; safe to run by hand.
#
#   make eval-daily            (or: scripts/eval_daily.sh)
#
# Exit codes: 0 = all 52 runs done (or nothing left to do), 3 = stopped at the daily limit (a
# normal day: run again tomorrow), 4 = another eval was already running, other = a real error
# (see the log). Logs: evals/logs/<date>.log (git-ignored).
set -uo pipefail

cd "$(dirname "$0")/.."
mkdir -p evals/logs
log="evals/logs/$(date +%Y-%m-%d).log"
exec >>"$log" 2>&1
echo "=== $(date -Is) eval-daily start ==="

# cron starts with a minimal PATH: add the usual places of uv and docker.
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

wait_for() {  # wait_for <name> <url> <seconds>
    for _ in $(seq 1 "$3"); do
        curl -fs -m 3 "$2" >/dev/null && { echo "$1 is up"; return 0; }
        sleep 1
    done
    echo "$1 did not come up at $2"
    return 1
}

# Qdrant and docs-mcp: use the running ones, else start the compose services.
if ! curl -fs -m 3 http://127.0.0.1:8001/health >/dev/null; then
    docker compose up -d qdrant docs-mcp
    wait_for docs-mcp http://127.0.0.1:8001/health 180 || exit 1
fi
# Langfuse (scores and traces): start it if it isn't running; the eval works without it.
if ! curl -fs -m 3 http://127.0.0.1:3000/api/public/health >/dev/null; then
    make langfuse-up
    wait_for langfuse http://127.0.0.1:3000/api/public/health 240 || echo "continuing without Langfuse"
fi

# Directly, not `make eval`: make turns the eval's exit code 3 into 2.
LANGFUSE_TRACING_ENVIRONMENT=eval uv run python -m evals.run
status=$?
echo "=== $(date -Is) eval-daily end: exit $status ==="
exit "$status"
