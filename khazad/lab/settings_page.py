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
}


def save_settings(values: Settings) -> None:
    """Save these settings and leave the others alone. The names are those of :func:`get_current_settings`."""
    cfg = ConfigManager()
    for name, value in values.items():
        if name == "tesseract":
            cfg.tesseract_cmd = value
        else:
            section, key = _PLACES[name]
            cfg.change(section, {key: value})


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
        The message for the user, and what the page shows from now on.
    """
    # An empty narrator means that no voice was picked
    changed = {
        name: value
        for name, value in values.items()
        if value != shown[name] and not (name == "narrator_voice_file" and not value)
    }
    save_settings(changed)
    if not changed:
        return "Nothing was changed on this page, so nothing was saved.", {**shown, **values}
    names = ", ".join(f"{name.replace('_', ' ')} {value}" for name, value in changed.items())
    return f"✅ Saved in {ConfigManager().config_path}: {names}", {**shown, **values}
