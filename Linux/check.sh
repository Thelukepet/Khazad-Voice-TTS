#!/bin/bash

# Change working directory to the project root
cd "$(dirname "$0")/.." || exit 1

if [ ! -x venv/bin/python ]; then
  echo "[ERROR] The Python environment was not found. Run ./Linux/install.sh first."
  exit 1
fi
venv/bin/python main.py --check "$@"
