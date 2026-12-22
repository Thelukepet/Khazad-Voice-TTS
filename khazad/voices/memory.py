"""Voice memory: the files that remember which voice each NPC has. One per game mode and voice engine."""

import json
from pathlib import Path
from typing import Dict

from khazad.settings.config import ConfigManager
from khazad.settings.files import read_json, save_file
from khazad.settings.logs import setup_logger

log = setup_logger("VOICES")


def get_memory_file_path(mode: str, backend: str) -> Path:
    """The file for a game mode (such as ``retail``) and a voice engine (``omnivoice`` or ``kokoro``)."""
    return ConfigManager.USER_DATA_DIR / f"npc_memory_{mode.lower()}_{backend.lower()}.json"


def load_npc_memory(mode: str, backend: str) -> Dict:
    """The remembered voices, by NPC name in lowercase. Files of older versions are brought up to date first."""
    _take_over_old_file(mode)
    _move_kokoro_voices(mode)
    memory = read_json(get_memory_file_path(mode, backend)) or {}
    # Older versions remembered unknown NPCs as narrator, so they never got a voice of their own
    return {key: entry for key, entry in memory.items() if entry.get("race") != "Narrator"}


def save_npc_memory(memory: Dict, mode: str, backend: str) -> None:
    """Save the remembered voices. When the disk refuses, the reading goes on and the user is told."""
    text = json.dumps(memory, indent=4)
    path = get_memory_file_path(mode, backend)
    try:
        save_file(path, text)
    except OSError as error:
        log.warning(f"The voices could not be saved in {path}: {error}")


def _take_over_old_file(mode: str) -> None:
    """Copy the file from before the engines had their own, or from when OmniVoice was called Lux."""
    target = get_memory_file_path(mode, "omnivoice")
    if target.exists():
        return
    for old in (get_memory_file_path(mode, "lux"), target.with_name(f"npc_memory_{mode.lower()}.json")):
        memory = read_json(old)
        if memory is not None:
            log.info(f"Taking over the voices from {old.name}")
            save_npc_memory(memory, mode, "omnivoice")
            return


def _move_kokoro_voices(mode: str) -> None:
    """Versions before 2.0 saved Kokoro voices in the OmniVoice file. Move them to the Kokoro file."""
    mixed = read_json(get_memory_file_path(mode, "omnivoice")) or {}
    # OmniVoice IDs look like "elf_male|1". "default" is its voice when there are no recordings
    moving = {
        key: entry
        for key, entry in mixed.items()
        if "|" not in entry.get("voice_id", "|") and entry["voice_id"] != "default"
    }
    if not moving:
        return
    kokoro = read_json(get_memory_file_path(mode, "kokoro")) or {}
    staying = {key: entry for key, entry in mixed.items() if key not in moving}
    try:
        # The Kokoro file goes first. When that fails, the voices are still in the other file
        save_file(get_memory_file_path(mode, "kokoro"), json.dumps({**moving, **kokoro}, indent=4))
        save_file(get_memory_file_path(mode, "omnivoice"), json.dumps(staying, indent=4))
        log.info(f"Moved {len(moving)} Kokoro voices to their own file")
    except OSError as error:
        log.warning(f"The Kokoro voices could not be moved to their own file: {error}")
