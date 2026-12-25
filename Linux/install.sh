#!/bin/bash

# Usage: ./Linux/install.sh [--python-bin <path>] [options of installer/steps.py]
# This file only looks for Python. The steps are in installer/steps.py, for Windows and Linux.

# Change working directory to the project root. A relative path of --python-bin is from the folder before that
started_in="$PWD"
cd "$(dirname "$0")/.." || exit 1

# Set Terminal Title
echo -ne "\033]0;KHAZAD VOICE TTS - INSTALLER\007"

function wait_for_key {
  if [ -t 0 ]; then
    read -n 1 -s -r -p "Press any key to continue..."
    echo ""
  fi
}

echo "=========================================================="
echo "                 KHAZAD VOICE TTS"
echo "      \"Baruk Khazad! The Voice of the Dwarves is upon you!\""
echo "=========================================================="
echo ""

PYTHON_CMD=""
if [ "$1" == "--python-bin" ]; then
  if [ -z "$2" ]; then
    echo "[ERROR] Give the path of Python after --python-bin."
    exit 1
  fi
  PYTHON_CMD="$2"
  shift 2
  if [[ "$PYTHON_CMD" == */* && "$PYTHON_CMD" != /* ]]; then PYTHON_CMD="$started_in/$PYTHON_CMD"; fi
else
  # Python 3.12 goes first. steps.py refuses a version that does not work, and says which one is needed
  for name in python3.12 python3.11 python3.10 python3; do
    if command -v "$name" > /dev/null; then
      PYTHON_CMD="$name"
      break
    fi
  done
fi

if ! command -v "$PYTHON_CMD" > /dev/null; then
  echo "[ERROR] Python was not found${PYTHON_CMD:+: $PYTHON_CMD}."
  echo "Install Python 3.12 with your package manager, pyenv or uv."
  wait_for_key
  exit 1
fi

echo "[INFO] Using Python: $PYTHON_CMD"
"$PYTHON_CMD" installer/steps.py "$@"
result=$?
echo ""
wait_for_key
exit $result
