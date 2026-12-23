"""NPC corrections: a small list that goes before the database. One line per NPC: Name,Gender,Race."""

import csv
import io
from pathlib import Path

from khazad.settings.config import ConfigManager
from khazad.settings.files import read_text, save_file

HEADER = """\
# Your own NPC corrections. They go before everything else, and updates never touch this file.
# Format: Name,Gender,Race   (race: Dwarf|Elf|Hobbit|Man, or Object for a thing that the narrator reads)
"""


def user_corrections_file() -> Path:
    return ConfigManager.USER_DATA_DIR / "npc_manual.csv"


def read_corrections(path: Path) -> dict[str, tuple[str, str, str]]:
    """Name, gender and race per NPC, by name in lowercase. Empty when there is no file."""
    if not path.exists():
        return {}
    corrections = {}
    for row in csv.reader(io.StringIO(read_text(path), newline="")):
        if len(row) < 3 or row[0].strip().startswith("#"):
            continue
        name, gender, race = (value.strip() for value in row[:3])
        corrections[name.lower()] = (name, gender.capitalize(), race.capitalize())
    return corrections


def add_user_corrections(corrections: list[tuple[str, str, str]]) -> None:
    """Add lines at the end of the user's file. What is in it already stays as it is."""
    path = user_corrections_file()
    text = read_text(path) if path.exists() else HEADER
    lines = io.StringIO()
    csv.writer(lines, lineterminator="\n").writerows(corrections)
    save_file(path, text.rstrip("\n") + "\n" + lines.getvalue())
