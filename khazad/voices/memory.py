"""Voice memory: the files that remember which voice each NPC has. One per game mode and voice engine."""

from pathlib import Path
from typing import Dict

from khazad.settings.config import ConfigManager
from khazad.settings.files import read_json, save_json
from khazad.settings.logs import setup_logger

log = setup_logger("VOICES")


def get_memory_file_path(mode: str, engine: str) -> Path:
    """The file for a game mode (such as ``retail``) and a voice engine (``omnivoice`` or ``kokoro``)."""
    return ConfigManager.USER_DATA_DIR / f"npc_memory_{mode.lower()}_{engine.lower()}.json"


def load_voice_memory(mode: str, engine: str) -> Dict:
    """The remembered voices, by NPC name in lowercase. Files of older versions are brought up to date first."""
    _take_over_old_file(mode)
    _move_kokoro_voices(mode)
    return {
        key: entry
        for key, entry in _read(get_memory_file_path(mode, engine)).items()
        # Older versions remembered unknown NPCs as narrator, so they never got a voice of their own
        if entry.get("race") != "Narrator"
        # Still possible when the voices could not be moved. OmniVoice is silent with a Kokoro voice
        and _is_kokoro_voice(entry) == (engine == "kokoro")
    }


def save_voice_memory(memory: Dict, mode: str, engine: str) -> None:
    """Save the remembered voices. When the disk refuses, the reading goes on and the user is told."""
    path = get_memory_file_path(mode, engine)
    try:
        save_json(path, memory)
    except OSError as error:
        log.warning(f"The voices could not be saved in {path}: {error}")


def _read(path: Path) -> Dict:
    """The entries in a file, without damaged ones."""
    return {
        key: entry
        for key, entry in (read_json(path) or {}).items()
        if isinstance(entry, dict) and isinstance(entry.get("voice_id"), str)
    }


def _is_kokoro_voice(entry: Dict) -> bool:
    """OmniVoice IDs look like "elf_male|1", or are "default" when there are no recordings."""
    return "|" not in entry["voice_id"] and entry["voice_id"] != "default"


def _take_over_old_file(mode: str) -> None:
    """Copy the file from before the engines had their own, or from when OmniVoice was called Lux."""
    target = get_memory_file_path(mode, "omnivoice")
    if target.exists():
        return
    for old in (get_memory_file_path(mode, "lux"), target.with_name(f"npc_memory_{mode.lower()}.json")):
        memory = _read(old)
        if memory:
            log.info(f"Taking over the voices from {old.name}")
            save_voice_memory(memory, mode, "omnivoice")
            return


def _move_kokoro_voices(mode: str) -> None:
    """Versions before 2.0 saved Kokoro voices in the OmniVoice file. Move them to the Kokoro file."""
    mixed = _read(get_memory_file_path(mode, "omnivoice"))
    moving = {key: entry for key, entry in mixed.items() if _is_kokoro_voice(entry)}
    if not moving:
        return
    staying = {key: entry for key, entry in mixed.items() if key not in moving}
    kokoro = _read(get_memory_file_path(mode, "kokoro"))
    try:
        # The Kokoro file goes first. When that fails, the voices are still in the other file
        save_json(get_memory_file_path(mode, "kokoro"), {**moving, **kokoro})
        save_json(get_memory_file_path(mode, "omnivoice"), staying)
        log.info(f"Moved {len(moving)} Kokoro voices to their own file")
    except OSError as error:
        log.warning(f"The Kokoro voices could not be moved to their own file: {error}")
