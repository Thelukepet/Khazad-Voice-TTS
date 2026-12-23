"""The graphics choices in the menu of the installers, and which one fits this computer. Needs only Python itself."""

import re
import subprocess
from pathlib import Path
from typing import NamedTuple, Optional

CPU = 4


class Choice(NamedTuple):
    title: str
    description: str


# The versions of torch behind these choices are in versions.py
CHOICES = {
    1: Choice("CUDA 12.1  -  Legacy", "For older drivers (527 or newer). RTX 20, 30 and 40 series, GTX 10 series."),
    2: Choice("CUDA 12.6  -  Standard", "Recommended for most NVIDIA cards, with driver 560 or newer."),
    3: Choice("CUDA 12.8  -  Latest", "Required for the RTX 50 series, with driver 570 or newer."),
    CPU: Choice("CPU only  -  Kokoro", "No NVIDIA card needed. OmniVoice (voice cloning) will NOT be available."),
}


class Card(NamedTuple):
    name: str
    driver: str = ""  # Empty when it is not known

    def __str__(self) -> str:
        return f"{self.name}, driver {self.driver}" if self.driver else self.name


def find_card() -> Optional[Card]:
    """The NVIDIA card of this computer, if there is one."""
    programs = [
        "nvidia-smi",
        r"C:\Windows\System32\nvidia-smi.exe",
        r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe",
    ]
    for program in programs:
        answer = _ask([program, "--query-gpu=name,driver_version", "--format=csv,noheader"])
        if answer:
            name, _, driver = answer.splitlines()[0].partition(",")
            return Card(name.strip(), driver.strip())

    # Part of older versions of Windows, and works without nvidia-smi. Gives lines such as ",NVIDIA GeForce RTX 4070"
    for line in _ask(["wmic", "path", "win32_VideoController", "get", "name", "/format:csv"]).splitlines():
        name = line.partition(",")[2].strip()
        if re.search("nvidia|geforce|rtx|gtx", name, re.IGNORECASE):
            return Card(name)
    return None


def _ask(command: list) -> str:
    """What a program prints, or nothing when it is missing or fails."""
    try:
        result = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),  # Only on Windows
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.decode(errors="replace").strip() if result.returncode == 0 else ""


def suggest(card: Optional[Card]) -> int:
    """The choice that fits this card."""
    if card is None:
        return CPU
    if re.search(r"\b50[5-9]0|blackwell", card.name, re.IGNORECASE):
        return 3
    driver = re.match(r"\d+", card.driver)
    # Not CUDA 12.8 for every new driver: torch for 12.8 no longer works on the GTX 10 series
    return 2 if driver and int(driver.group()) >= 560 else 1


def installed_choice(folder: Path) -> Optional[int]:
    """The choice of an earlier installation. The version of torch ends with it, such as ``torch-2.5.1+cu121``."""
    endings = {"cu121": 1, "cu126": 2, "cu128": 3, "cpu": CPU}
    for pattern in ("Lib/site-packages", "lib/python*/site-packages"):  # Windows, Linux
        for found in (folder / "venv").glob(f"{pattern}/torch-*.dist-info"):
            ending = found.name[: -len(".dist-info")].partition("+")[2]
            if ending in endings:
                return endings[ending]
    return None
