#!/bin/bash
set -euo pipefail

# Evaluation harness executes the container with exactly three arguments:
#   1) input_code_path
#   2) output_result_path
#   3) qgenie_api_key
#
# Example:
#   docker run --rm -v /host/input:/data/input -v /host/output:/data/output \
#     my-agent-image /data/input /data/output qgenie_api_key
#
# This script adapts those args to our Python entrypoint.
INPUT_CODE_PATH="${1:-/workspace}"
OUTPUT_RESULT_PATH="${2:-/workspace/output}"
QGENIE_API_KEY_ARG="${3:-}"

export QGENIE_API_KEY="${QGENIE_API_KEY_ARG}"

python -m agent.main "${INPUT_CODE_PATH}" "${OUTPUT_RESULT_PATH}"
