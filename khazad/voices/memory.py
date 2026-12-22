"""Voice memory: the files that remember which voice each NPC has."""

import json
from pathlib import Path
from typing import Dict

from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("VOICES")


def get_memory_file_path(mode: str, backend: str) -> Path:
    """
    Constructs the path for the NPC memory file based on mode and backend.
    This ensures Kokoro (CPU) and OmniVoice (GPU) maintain separate voice databases.

    Parameters
    ----------
    mode : str
        Game mode ('retail' or 'echoes').
    backend : str
        TTS backend ('omnivoice' or 'kokoro').

    Returns
    -------
    Path
        The full path to the json file.
    """
    return ConfigManager.USER_DATA_DIR / f"npc_memory_{mode.lower()}_{backend.lower()}.json"


def _migrate_legacy_memory_files():
    """One-time migration: rename *_lux.json memory files to *_omnivoice.json.

    The project renamed the GPU backend from "Lux" to "OmniVoice". This ensures
    existing users keep their NPC voice associations after upgrading.
    """
    for mode in ("retail", "echoes"):
        legacy = ConfigManager.USER_DATA_DIR / f"npc_memory_{mode}_lux.json"
        target = ConfigManager.USER_DATA_DIR / f"npc_memory_{mode}_omnivoice.json"
        if legacy.exists() and not target.exists():
            try:
                legacy.rename(target)
                log.info(f"Migrated memory file: {legacy.name} → {target.name}")
            except OSError as exc:
                log.warning(f"Could not migrate {legacy.name}: {exc}")


def load_npc_memory(mode: str, backend: str = "omnivoice") -> Dict:
    """
    Loads the database of previously seen NPCs for the specific engine backend.

    Parameters
    ----------
    mode : str
        Game mode ('retail' or 'echoes').
    backend : str
        TTS backend name ('omnivoice' or 'kokoro').

    Returns
    -------
    dict
        Memory database.
    """
    # One-time migration: rename *_lux.json → *_omnivoice.json for existing users
    _migrate_legacy_memory_files()

    memory_file = get_memory_file_path(mode, backend)

    # Fallback to legacy file if new backend-specific file doesn't exist yet
    # This prevents data loss for existing users updating to the new version.
    if not memory_file.exists() and backend == "omnivoice":
        legacy_path = ConfigManager.USER_DATA_DIR / f"npc_memory_{mode.lower().strip()}.json"
        if legacy_path.exists():
            log.info(f"Migrating legacy memory file to {memory_file}")
            try:
                with open(legacy_path, "r") as f:
                    data = json.load(f)
                save_npc_memory(data, mode, backend)
                return data
            except json.JSONDecodeError:
                pass

    if memory_file.exists():
        try:
            with open(memory_file, "r") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}
    return {}


def save_npc_memory(memory: Dict, mode: str, backend: str = "omnivoice"):
    """
    Saves the NPC memory database to disk, specific to the backend.

    Parameters
    ----------
    memory : Dict
        Data to save (dict of {npc_key: NPC dict}).
    mode : str
        Game mode.
    backend : str
        TTS backend ('omnivoice' or 'kokoro').
    """
    memory_file = get_memory_file_path(mode, backend)
    with open(memory_file, "w") as f:
        json.dump(memory, f, indent=4)
