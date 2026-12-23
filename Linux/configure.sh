#!/bin/bash

# Define Colors (Matches the "0B" Aqua/Cyan vibe)
CYAN='\033[0;36m'
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Ensure we run from the script folder
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit

# Clear screen to mimic cls/@echo off
clear

echo -e "${CYAN}==========================================================${NC}"
echo -e "${CYAN}                KHAZAD VOICE CONFIGURATION                ${NC}"
echo -e "${CYAN}    \"Forge your settings. Config your settings for CPU or GPU.\"${NC}"
echo -e "${CYAN}==========================================================${NC}"
echo ""

# --- Check for Venv ---
if [ ! -x venv/bin/python ]; then
    echo -e "${RED}[ERROR] Virtual environment not found. Run install.sh first.${NC}"
    echo "Note: Do not copy a 'venv' folder from Windows; it must be recreated on Linux."
    read -rp "Press Enter to exit..."
    exit 1
fi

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
if ! venv/bin/python main.py --voice-lab; then
    read -rp "An error occurred. Press Enter to exit..."
fi
