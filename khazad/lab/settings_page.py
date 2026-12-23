"""Reads and saves the settings shown in Voice Lab."""

# > Standard Library
from typing import Dict, Tuple, Union

# > Local Dependencies
from khazad.settings.config import ConfigManager

Settings = Dict[str, Union[float, int, str]]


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
}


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
    return "\n\n".join(lines), now_shown


def _describe(settings: Settings) -> str:
    return ", ".join(f"{name.replace('_', ' ')} {value or 'not given'}" for name, value in settings.items())
