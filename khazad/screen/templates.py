"""The templates: small pictures of corners and ornaments that mark the quest window."""

from pathlib import Path
from typing import Dict, Optional, Tuple

import cv2
import numpy as np

from khazad.screen.resolution import base_resolution, get_screen_resolution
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


def _read_picture(path: Path) -> Optional[np.ndarray]:
    """The picture in grayscale, or None. On Windows cv2.imread cannot open a path with a letter such as ë."""
    try:
        return cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
    except (OSError, cv2.error):  # No file, or an empty one
        return None


def load_scaled_template(
    template_path: Path,
    target_resolution: Optional[Tuple[int, int]] = None,
) -> np.ndarray:
    """
    Loads a template image and scales it to match the target resolution.

    Parameters
    ----------
    template_path : Path
        Path to the template image file.
    target_resolution : tuple, optional
        Target (width, height). Defaults to detected screen resolution.

    Returns
    -------
    np.ndarray
        Grayscale template, scaled to the target resolution.
    """
    if target_resolution is None:
        target_resolution = get_screen_resolution()

    template = _read_picture(template_path)
    if template is None:
        raise FileNotFoundError(f"Template not found: {template_path}")

    scale = target_resolution[0] / base_resolution()[0]

    # Skip scaling if we're already at (or very close to) base resolution
    if abs(scale - 1.0) < 0.01:
        return template

    h, w = template.shape[:2]
    new_w = max(5, int(w * scale))
    new_h = max(5, int(h * scale))

    # Use INTER_AREA for downscale (anti-aliasing), INTER_CUBIC for upscale
    interpolation = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
    scaled = cv2.resize(template, (new_w, new_h), interpolation=interpolation)

    log.debug(
        f"📐 Scaled template {template_path.name}: "
        f"{w}x{h} -> {new_w}x{new_h} (scale: {scale:.3f})"
    )
    return scaled


def load_default_templates(
    mode: str, target_resolution: Optional[Tuple[int, int]] = None
) -> Optional[Dict[str, np.ndarray]]:
    """Load the shipped templates, scaled to a screen size.

    Parameters
    ----------
    mode : str
        ``retail`` or ``echoes``.
    target_resolution : tuple, optional
        (width, height). Defaults to the detected screen resolution.

    Returns
    -------
    dict or None
        ``{key: grayscale image}``, or None when a file is missing.
    """
    folder = ConfigManager().get_path("templates_dir")
    templates = {}
    for key, name in DEFAULT_FILES[mode].items():
        try:
            templates[key] = load_scaled_template(
                folder / name, target_resolution
            )
        except FileNotFoundError:
            log.warning(f"⚠️ Default template missing: {name}")
            return None
    return templates


def load_user_templates(mode: str = "retail") -> Optional[Dict[str, np.ndarray]]:
    """Load the templates for ``mode``: the user's own when complete, otherwise the shipped ones.

    The user's own templates are used as they are, because they were taken from the user's own
    screen. The shipped ones are scaled to the detected screen resolution.
    """
    files = user_template_files(mode)
    own = {key: _read_picture(path) for key, path in files.items()}
    if all(picture is not None for picture in own.values()):
        log.debug(f"📐 Using user-calibrated templates for {mode}")
        return own

    log.info(
        f"📐 User templates missing for {mode} — "
        f"auto-scaling defaults to detected resolution"
    )
    templates = load_default_templates(mode)
    if templates:
        log.info(f"📐 Loaded {len(templates)} auto-scaled default templates for {mode}")
    return templates
