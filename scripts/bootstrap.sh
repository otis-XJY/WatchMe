#!/usr/bin/env bash
set -euo pipefail

ENV_NAME="${WATCHME_ENV_NAME:-watchme}"
CONFIG_FILE="${WATCHME_CONFIG_FILE:-config.yaml}"

echo "[WatchMe] Checking conda..."
if ! command -v conda >/dev/null 2>&1; then
  echo "conda not found. Please install Miniconda/Anaconda first."
  exit 1
fi

echo "[WatchMe] Creating/updating conda environment: ${ENV_NAME}"
if conda env list | awk '{print $1}' | rg "^${ENV_NAME}$" >/dev/null 2>&1; then
  conda env update -n "${ENV_NAME}" -f environment.yml --prune
else
  conda env create -n "${ENV_NAME}" -f environment.yml
fi

echo "[WatchMe] Installing project dependencies with pip"
conda run -n "${ENV_NAME}" python -m pip install --upgrade pip
conda run -n "${ENV_NAME}" python -m pip install -r requirements.txt

if [[ ! -f "${CONFIG_FILE}" ]]; then
  echo "[WatchMe] Initializing ${CONFIG_FILE} from config.example.yaml"
  cp config.example.yaml "${CONFIG_FILE}"
else
  echo "[WatchMe] Found existing ${CONFIG_FILE}, skipping init"
fi

echo "[WatchMe] Bootstrap complete."
echo "Next:"
echo "  conda activate ${ENV_NAME}"
echo "  python scripts/healthcheck.py"
echo "  python -m watchme"
