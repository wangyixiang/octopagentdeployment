#!/usr/bin/env bash
# Octop deployment smoke test.
# Usage: bash scripts/verify-octop.sh [BASE_URL]
set -uo pipefail

BASE_URL="${1:-http://127.0.0.1:8088}"
FAILED=0

pass() { printf 'PASS  %s\n' "$1"; }
fail() { printf 'FAIL  %s\n' "$1"; FAILED=$((FAILED + 1)); }
info() { printf '%s\n' "----  $1"; }

info "Octop version"
if VERSION="$(octop --version 2>&1)"; then
    printf '      %s\n' "$VERSION"
    pass "octop --version"
else
    printf '      %s\n' "$VERSION"
    fail "octop --version"
fi

info "Health endpoint: ${BASE_URL}/api/health"
if command -v curl >/dev/null 2>&1; then
    if HEALTH="$(curl -fsS --max-time 10 "${BASE_URL}/api/health" 2>&1)"; then
        printf '      %s\n' "$HEALTH"
        case "$HEALTH" in
            *'"ok":true'*) pass "health endpoint" ;;
            *) fail "health endpoint returned ok!=true" ;;
        esac
    else
        printf '      %s\n' "$HEALTH"
        fail "health endpoint unreachable"
    fi
else
    fail "curl not found"
fi

info "Admin users"
if USERS="$(octop --json user list 2>&1)"; then
    printf '%s\n' "$USERS" | head -n 20
    case "$USERS" in
        *'"username"'*) pass "user list" ;;
        *) fail "user list returned no users" ;;
    esac
else
    printf '%s\n' "$USERS"
    fail "user list"
fi

info "Providers"
if PROVIDERS="$(octop --json provider list 2>&1)"; then
    printf '%s\n' "$PROVIDERS" | head -n 30
    case "$PROVIDERS" in
        *'"name"'*) pass "provider list" ;;
        *) fail "no provider configured" ;;
    esac
else
    printf '%s\n' "$PROVIDERS"
    fail "provider list"
fi

info "Resolved models"
if MODELS="$(octop --json models list 2>&1)"; then
    printf '%s\n' "$MODELS" | head -n 30
    case "$MODELS" in
        *'"model"'*) pass "models list" ;;
        *) fail "no resolved model" ;;
    esac
else
    printf '%s\n' "$MODELS"
    fail "models list"
fi

info "Active model"
if ACTIVE="$(octop models active 2>&1)"; then
    printf '      %s\n' "$ACTIVE"
    case "$ACTIVE" in
        *unset*|*"未设置"*|"") fail "active model unset" ;;
        *) pass "active model" ;;
    esac
else
    printf '      %s\n' "$ACTIVE"
    fail "models active"
fi

info "Agents"
if AGENTS="$(octop --json agent list 2>&1)"; then
    printf '%s\n' "$AGENTS" | head -n 40
    case "$AGENTS" in
        *'"agent_id"'*) pass "agent list" ;;
        *) info "no agent yet (not a deployment failure)" ;;
    esac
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
