#!/bin/bash
source "$(dirname "$(readlink -f "$0")")/_shared.sh"

prepare "CHECK"
venv/bin/python main.py --check "$@"
