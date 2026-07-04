#!/usr/bin/env bash
set -euo pipefail

if [[ -x /app/solution/solve.sh ]]; then
  exec /app/solution/solve.sh "$@"
fi

exec "$(dirname "$0")/solution/solve.sh" "$@"
