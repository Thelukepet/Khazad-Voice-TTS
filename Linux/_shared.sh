# Shared by the other scripts in this folder. Do not start this file yourself.

RED='\033[0;31m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
NC='\033[0m' # No Color

# Work in the project root
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

function wait_for_enter {
  read -rp "Press Enter to close this window..."
}

# prepare <title of the window>: stops when Khazad is not installed
function prepare {
  echo -ne "\033]0;KHAZAD VOICE - $1\007"
  if [ ! -x venv/bin/python ]; then
    echo -e "${RED}[ERROR]${NC} The Python environment was not found. Run ./Linux/install.sh first."
    echo "Do not copy a 'venv' folder from Windows. It must be made on Linux."
    wait_for_enter
    exit 1
  fi
}

# start_mode <mode> <name>: asks for voice mix, and starts Khazad
function start_mode {
  prepare "${2^^} MODE"
  echo -e "${CYAN}[INFO]${NC} Starting $2 Mode..."
  echo ""
  echo "  1. $2 Mode"
  echo -e "  2. $2 Mode + Voice Mix ${YELLOW}[Experimental]${NC}"
  echo ""
  local choice options=()
  read -rp "Enter choice (1 or 2): " choice
  if [ "$choice" = "2" ]; then options=(--voice-mix); fi

  venv/bin/python main.py --mode "$1" "${options[@]}"
  finish $?
}

# finish <exit code>: keeps the window open, so that the last messages can be read
function finish {
  if [ "$1" -ne 0 ]; then
    echo -e "${RED}[ERROR]${NC} Khazad stopped with code $1. The reason is above. ./Linux/check.sh tests every part."
  fi
  wait_for_enter
  exit "$1"
}
