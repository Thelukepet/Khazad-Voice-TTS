"""The templates: small pictures of corners and ornaments that mark the quest window."""

from pathlib import Path
from typing import Dict, Optional

import cv2
import numpy as np

from khazad.screen.matching import resize
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("TEMPLATES")

# Shipped with the app, used until the user calibrates
DEFAULT_FILES = {
    "retail": {
        "start": "start_leaf.png",
        "end": "end_leaf.png",
        "corner": "body_upper_left_corner.png",
        "intersect": "intersection.png",
        "icon": "filter_icon.png",
    },
    "echoes": {
        "left_plant": "example_echoes_left_plant.png",
        "right_plant": "example_echoes_right_plant.png",
        "tl_corner": "example_echoes_tl_corner.png",
        "br_corner": "example_echoes_br_corner.png",
    },
}
_USER_PREFIX = {"retail": "user", "echoes": "echoes"}


def user_template_files(mode: str) -> Dict[str, Path]:
    """Where calibration saves the user's own templates for ``mode``."""
    folder = ConfigManager.USER_DATA_DIR / "templates"
    return {
        key: folder / f"{_USER_PREFIX[mode]}_{key}.png"
        for key in DEFAULT_FILES[mode]
    }


def read_picture(path: Path, colour: bool = False) -> Optional[np.ndarray]:
    """The picture in grayscale or BGR, or None. On Windows cv2.imread cannot open a path with a letter such as ë."""
    try:
        data = np.frombuffer(path.read_bytes(), np.uint8)
        return cv2.imdecode(data, cv2.IMREAD_COLOR if colour else cv2.IMREAD_GRAYSCALE)
    except (OSError, cv2.error):  # No file, or an empty one
        return None


def load_default_templates(mode: str, scale: float) -> Optional[Dict[str, np.ndarray]]:
    """The shipped templates for ``mode``, made ``scale`` times as large. None when a file is missing."""
    folder = ConfigManager().get_path("templates_dir")
    templates = {}
    for key, name in DEFAULT_FILES[mode].items():
        picture = read_picture(folder / name)
        if picture is None:
            log.warning(f"⚠️ Default template missing: {name}")
            return None
        templates[key] = resize(picture, scale)
    return templates


def load_own_templates(mode: str) -> Optional[Dict[str, np.ndarray]]:
    """The templates from the user's own calibration, or None when they are not complete.

    They are used as they are, because they were taken from the user's own screen.
    """
    own = {key: read_picture(path) for key, path in user_template_files(mode).items()}
    return own if all(picture is not None for picture in own.values()) else None
