#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   QGENIE_API_KEY=... IMAGE=my-agent-image ./test_cases/run_all_local.sh
#
# This script is for Linux/macOS shells. On Windows, run the docker commands
# manually as shown in README.md.

IMAGE="${IMAGE:-my-agent-image}"
QGENIE_API_KEY="${QGENIE_API_KEY:-}"

if [[ -z "$QGENIE_API_KEY" ]]; then
  echo "QGENIE_API_KEY is required" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

cases=(
  "tc01_stack_overflow"
  "tc02_use_after_free"
  "tc03_null_deref"
)

for c in "${cases[@]}"; do
  echo "== Running $c =="
  rm -rf "$ROOT/test_cases/$c/output"
  mkdir -p "$ROOT/test_cases/$c/output"

  docker run --rm \
    -v "$ROOT/test_cases/$c/input:/data/input" \
    -v "$ROOT/test_cases/$c/output:/data/output" \
    "$IMAGE" /data/input /data/output "$QGENIE_API_KEY"

  diff -u "$ROOT/test_cases/$c/expected/report.json" "$ROOT/test_cases/$c/output/report.json"
  echo "OK: $c"
done

echo "ALL OK"
