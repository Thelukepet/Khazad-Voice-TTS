#!/bin/bash

source "$(dirname "$(readlink -f "$0")")/_shared.sh"
prepare "CONFIGURATION"

# Clear screen to mimic cls/@echo off
clear

echo -e "${CYAN}==========================================================${NC}"
echo -e "${CYAN}                KHAZAD VOICE CONFIGURATION                ${NC}"
echo -e "${CYAN}    \"Forge your settings. Config your settings for CPU or GPU.\"${NC}"
echo -e "${CYAN}==========================================================${NC}"
echo ""

# --- 1. CHECK FFMPEG ---
if ! command -v ffmpeg &> /dev/null; then
    echo -e "${CYAN}[NOTE]${NC} FFmpeg was not found. Voice Lab needs it to add your own voice recordings."
    echo "Everything else works without it."
    echo ""
    read -rp "Install FFmpeg now? (y/n): " install_choice
    if [[ "$install_choice" =~ ^[Yy]$ ]]; then
        echo -e "${GREEN}[INFO] Installing... (Root password may be required)${NC}"
        if command -v apt &> /dev/null; then
            sudo apt update && sudo apt install -y ffmpeg
        elif command -v dnf &> /dev/null; then
            sudo dnf install -y ffmpeg
        elif command -v pacman &> /dev/null; then
            sudo pacman -S --noconfirm ffmpeg
        elif command -v brew &> /dev/null; then
            brew install ffmpeg
        fi
        command -v ffmpeg &> /dev/null || echo -e "${RED}[NOTE] That did not work. You can install FFmpeg yourself later.${NC}"
    fi
fi

# --- 2. LAUNCH APP ---
echo ""
echo -e "${GREEN}[INFO] Starting Voice Lab...${NC}"
venv/bin/python main.py --voice-lab
result=$?
if [ $result -ne 0 ]; then finish $result; fi
