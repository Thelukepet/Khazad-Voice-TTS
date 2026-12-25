"""Reads and saves the settings shown in Voice Lab."""

# > Standard Library
from typing import Dict, List, Tuple, Union

# > Local Dependencies
from khazad.settings.config import ConfigManager
from khazad.triggers.keys import DEFAULT_READ_KEY, DEFAULT_STOP_KEY, automatic_reading, key_name, label, saved_key

Settings = Dict[str, Union[float, int, str]]

# The key settings, with what an empty field means
_KEYS = {
    "retail_read_key": "",
    "echoes_read_key": DEFAULT_READ_KEY,
    "static_read_key": DEFAULT_READ_KEY,
    "stop_key": DEFAULT_STOP_KEY,
}


def get_current_settings() -> Settings:
    """
    Reads current settings from ConfigManager (INI).

    Returns
    -------
    dict
        A dictionary containing the current configuration values.
        Keys include:
        - 'volume': float
        - 'omnivoice_volume': float
        - 'speed': float
        - 'steps': int
        - 'threshold': float
        - 'tesseract': str
        - 'chunk_size': int
        - 'gender': str, empty when not given
        - 'automatic_reading': bool, a clicked NPC starts a reading in retail
        - 'retail_read_key', 'echoes_read_key', 'static_read_key', 'stop_key': str
    """
    cfg = ConfigManager()

    settings = {
        "volume": cfg.config.getfloat("TTSSettings", "default_volume", fallback=0.4),
        "omnivoice_volume": cfg.config.getfloat(
            "TTSSettings", "omnivoice_volume", fallback=0.4
        ),
        "speed": cfg.config.getfloat("TTSSettings", "tts_speed", fallback=1.1),
        "steps": cfg.config.getint("TTSSettings", "tts_wave_steps", fallback=6),
        "threshold": cfg.config.getfloat(
            "Detection", "template_threshold", fallback=0.5
        ),
        "tesseract": cfg.tesseract_cmd,
        "chunk_size": cfg.config.getint(
            "TTSSettings", "omnivoice_chunk_size", fallback=2
        ),
        "narrator_voice_file": cfg.config.get(
            "TTSSettings", "narrator_voice_file", fallback="narrator_1.flac"
        ),
        "gender": cfg.get_str("PlayerIdentity", "character_gender"),
        "automatic_reading": automatic_reading(),
        **{name: _shown_key(name) for name in _KEYS},
    }

    return settings


# Where each setting is in config.ini
_PLACES = {
    "volume": ("TTSSettings", "default_volume"),
    "omnivoice_volume": ("TTSSettings", "omnivoice_volume"),
    "speed": ("TTSSettings", "tts_speed"),
    "steps": ("TTSSettings", "tts_wave_steps"),
    "chunk_size": ("TTSSettings", "omnivoice_chunk_size"),
    "narrator_voice_file": ("TTSSettings", "narrator_voice_file"),
    "threshold": ("Detection", "template_threshold"),
    "gender": ("PlayerIdentity", "character_gender"),
    "automatic_reading": ("Keys", "automatic_reading"),
    **{name: ("Keys", name) for name in _KEYS},
}


def _shown_key(name: str) -> str:
    """The key in the settings. One that does not exist is shown too, so the user can correct it."""
    saved = saved_key(name)
    return key_name(saved) or saved or _KEYS[name]


def _check_keys(values: Settings) -> Tuple[Settings, List[str]]:
    """Leave out the keys that cannot be used. Returns the other settings, and what is wrong."""
    checked, problems = dict(values), []
    for name in _KEYS.keys() & values.keys():
        typed = (values[name] or "").strip()
        key = key_name(typed) if typed else _KEYS[name]
        if key is None:
            del checked[name]
            problems.append(f"⚠️ There is no key '{typed}' to choose for {name.replace('_', ' ')}. That key was not saved.")
        else:
            checked[name] = key
    stop = checked.get("stop_key")
    readers = [checked.get(name) for name in _KEYS if name != "stop_key"]
    if checked.get("automatic_reading") is False and not checked.get("retail_read_key"):
        readers.append(DEFAULT_READ_KEY)  # What an empty field means then
    if stop and stop in readers:
        problems.append(f"⚠️ {label(stop)} cannot both read and stop. No key was saved.")
        checked = {name: value for name, value in checked.items() if name not in _KEYS}
    return checked, problems


def save_settings(values: Settings) -> None:
    """Save these settings and leave the others alone. The names are those of :func:`get_current_settings`."""
    cfg = ConfigManager()
    sections: Dict[str, Settings] = {}
    for name, value in values.items():
        if name == "tesseract":
            cfg.tesseract_cmd = value  # Also forgets the program that was found before
        else:
            section, key = _PLACES[name]
            sections.setdefault(section, {})[key] = value
    for section, changes in sections.items():
        cfg.change(section, changes)


def save_changes(values: Settings, shown: Settings) -> Tuple[str, Settings]:
    """Save what the user changed on a page of Voice Lab.

    Parameters
    ----------
    values : dict
        What the page shows now.
    shown : dict
        What it showed when it was opened or last saved.

    Returns
    -------
    tuple
        The message for the user, and what to compare with at the next save.
    """
    values, problems = _check_keys(values)
    # An empty narrator means that no voice was picked
    changed = {
        name: value
        for name, value in values.items()
        if value != shown[name] and not (name == "narrator_voice_file" and not value)
    }
    save_settings(changed)
    saved = get_current_settings()
    now_shown = {**shown, **values}
    # Another page saved these, or the browser page was reloaded and shows the values from the start
    outdated = {name: saved[name] for name in values if name not in changed and saved[name] != shown[name]}

    lines = []
    if changed:
        lines.append(f"✅ Saved in {ConfigManager().config_path}: {_describe(changed)}.")
    else:
        lines.append("Nothing was changed on this page, so nothing was saved.")
    if outdated:
        lines.append(f"Saved earlier and not changed now: {_describe(outdated)}.")
        if not changed:
            lines.append("Save again to use the values on this page instead.")
            now_shown.update(outdated)
    if "automatic_reading" in changed and not (changed["automatic_reading"] or saved["retail_read_key"]):
        lines.append(f"Without automatic reading, {label(DEFAULT_READ_KEY)} reads in retail. You can choose another key.")
    return "\n\n".join(lines + problems), now_shown


def _describe(settings: Settings) -> str:
    def words(value) -> str:
        if isinstance(value, bool):
            return "on" if value else "off"
        return str(value or "not given")

    return ", ".join(f"{name.replace('_', ' ')} {words(value)}" for name, value in settings.items())
