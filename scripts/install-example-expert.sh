#!/usr/bin/env bash
# Install examples/cli-deploy-tutor into an Octop instance and optionally create an agent.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SOURCE_DIR="$REPO_ROOT/examples/cli-deploy-tutor"
EXPERT_ID=""
CONTAINER=""
OCTOP_HOME_DIR="${OCTOP_HOME:-$HOME/.octop}"
CREATE_AGENT=0
AS_USER="admin"
AGENT_NAME="CLI 部署教练"

usage() {
    cat <<'EOF'
Install the cli-deploy-tutor expert into Octop.

Usage:
  bash scripts/install-example-expert.sh [OPTIONS]

Options:
  --container NAME     Install into a running Docker container (default: local ~/.octop)
  --home DIR           Local Octop home (default: $OCTOP_HOME or ~/.octop)
  --create-agent       Run `octop agent from-expert` after copying
  --user NAME          Acting user for agent creation (default: admin)
  --agent-name NAME    Display name for the created agent
  -h, --help           Show this help

Examples:
  bash scripts/install-example-expert.sh --create-agent
  bash scripts/install-example-expert.sh --container octop --create-agent
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --container) CONTAINER="${2:?missing container name}"; shift 2 ;;
        --home) OCTOP_HOME_DIR="${2:?missing home directory}"; shift 2 ;;
        --create-agent) CREATE_AGENT=1; shift ;;
        --user) AS_USER="${2:?missing username}"; shift 2 ;;
        --agent-name) AGENT_NAME="${2:?missing agent name}"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
done

if [ ! -f "$SOURCE_DIR/manifest.json" ]; then
    echo "error: expert source not found: $SOURCE_DIR" >&2
    exit 1
fi

EXPERT_ID="$(sed -n 's/^[[:space:]]*"id"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$SOURCE_DIR/manifest.json" | head -n 1)"
if [ -z "$EXPERT_ID" ]; then
    echo "error: cannot read expert id from $SOURCE_DIR/manifest.json" >&2
    exit 1
fi

stamp="$(date +%Y%m%d%H%M%S)"

if [ -n "$CONTAINER" ]; then
    if ! docker inspect "$CONTAINER" >/dev/null 2>&1; then
        echo "error: container not found: $CONTAINER" >&2
        exit 1
    fi
    target="/data/.octop/expert_market/$EXPERT_ID"
    docker exec "$CONTAINER" mkdir -p /data/.octop/expert_market
    if docker exec "$CONTAINER" test -e "$target"; then
        docker exec "$CONTAINER" mv "$target" "${target}.bak.${stamp}"
        echo "moved previous expert to ${target}.bak.${stamp}"
    fi
    docker cp "$SOURCE_DIR" "$CONTAINER:${target}"
    echo "installed expert: ${CONTAINER}:${target}"
    if [ "$CREATE_AGENT" -eq 1 ]; then
        docker exec "$CONTAINER" octop agent from-expert "$EXPERT_ID" \
            --name "$AGENT_NAME" --user "$AS_USER"
    fi
    echo
    echo "next: docker exec -it $CONTAINER octop agent list"
    exit 0
fi

mkdir -p "$OCTOP_HOME_DIR/expert_market"
target="$OCTOP_HOME_DIR/expert_market/$EXPERT_ID"
if [ -e "$target" ]; then
    mv "$target" "${target}.bak.${stamp}"
    echo "moved previous expert to ${target}.bak.${stamp}"
fi
cp -a "$SOURCE_DIR" "$target"
echo "installed expert: $target"

if [ "$CREATE_AGENT" -eq 1 ]; then
    OCTOP_HOME="$OCTOP_HOME_DIR" octop agent from-expert "$EXPERT_ID" \
        --name "$AGENT_NAME" --user "$AS_USER"
fi

echo
echo "next: octop agent list"
