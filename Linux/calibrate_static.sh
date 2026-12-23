#!/bin/bash
source "$(dirname "$(readlink -f "$0")")/_shared.sh"

prepare "STATIC CALIBRATION"
venv/bin/python main.py --calibrate static
finish $?
