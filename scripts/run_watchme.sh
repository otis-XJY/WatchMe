#!/usr/bin/env bash
set -euo pipefail

ENV_NAME="${WATCHME_ENV_NAME:-watchme}"
CONFIG_FILE="${WATCHME_CONFIG_FILE:-config.yaml}"

if ! command -v conda >/dev/null 2>&1; then
  echo "conda not found. Please install Miniconda/Anaconda first."
  exit 1
fi

if [[ ! -f "${CONFIG_FILE}" ]]; then
  echo "${CONFIG_FILE} not found. Run scripts/bootstrap.sh first."
  exit 1
fi

echo "[WatchMe] Running healthcheck..."
conda run -n "${ENV_NAME}" python scripts/healthcheck.py --config "${CONFIG_FILE}"

echo "[WatchMe] Starting WatchMe..."
conda run -n "${ENV_NAME}" python -m watchme
