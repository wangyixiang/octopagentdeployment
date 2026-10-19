#!/usr/bin/env bash
# End-to-end smoke test for a native or Docker Octop deployment.
set -uo pipefail

CONTAINER=""
BASE_URL="http://127.0.0.1:8088"
FAILED=0

usage() {
    cat <<'EOF'
Usage: bash scripts/verify-deployment.sh [OPTIONS]

Options:
  --container NAME   Verify a running Docker container
  --url URL          Health endpoint base URL (default: http://127.0.0.1:8088)
  -h, --help         Show this help
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --container) CONTAINER="${2:?missing container name}"; shift 2 ;;
        --url) BASE_URL="${2:?missing url}"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
done

pass() { printf 'PASS  %s\n' "$1"; }
fail() { printf 'FAIL  %s\n' "$1"; FAILED=$((FAILED + 1)); }
info() { printf '\n== %s ==\n' "$1"; }

run() {
    if [ -n "$CONTAINER" ]; then
        docker exec "$CONTAINER" "$@"
    else
        "$@"
    fi
}

info "version"
if run octop --version; then pass "octop --version"; else fail "octop --version"; fi

info "health"
if HEALTH="$(curl -fsS --max-time 10 "$BASE_URL/api/health" 2>&1)"; then
    printf '%s\n' "$HEALTH"
    case "$HEALTH" in *'"ok":true'*) pass "health" ;; *) fail "health ok!=true" ;; esac
else
    printf '%s\n' "$HEALTH"
    fail "health unreachable"
fi

info "admin users"
if USERS="$(run octop --json user list 2>&1)"; then
    printf '%s\n' "$USERS" | head -n 20
    case "$USERS" in *'"username"'*) pass "users" ;; *) fail "no users" ;; esac
else
    printf '%s\n' "$USERS"
    fail "user list"
fi

info "providers"
if PROVIDERS="$(run octop --json provider list 2>&1)"; then
    printf '%s\n' "$PROVIDERS" | head -n 30
    case "$PROVIDERS" in *'"name"'*) pass "providers" ;; *) fail "no provider" ;; esac
else
    printf '%s\n' "$PROVIDERS"
    fail "provider list"
fi

info "models"
if MODELS="$(run octop --json models list 2>&1)"; then
    printf '%s\n' "$MODELS" | head -n 30
    case "$MODELS" in *'"model"'*) pass "models" ;; *) fail "no model" ;; esac
else
    printf '%s\n' "$MODELS"
    fail "models list"
fi

info "active model"
if ACTIVE="$(run octop models active 2>&1)"; then
    printf '%s\n' "$ACTIVE"
    case "$ACTIVE" in *unset*|*"未设置"*|"") fail "active model unset" ;; *) pass "active model" ;; esac
else
    printf '%s\n' "$ACTIVE"
    fail "models active"
fi

info "agents"
if AGENTS="$(run octop --json agent list 2>&1)"; then
    printf '%s\n' "$AGENTS" | head -n 40
    case "$AGENTS" in *'"agent_id"'*) pass "agents" ;; *) info "no agent yet" ;; esac
else
    printf '%s\n' "$AGENTS"
    fail "agent list"
fi

echo
if [ "$FAILED" -eq 0 ]; then
    echo "RESULT: PASS"
    exit 0
fi
echo "RESULT: FAIL (${FAILED} check(s) failed)"
exit 1
