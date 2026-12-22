"""Layout: the distances between the templates and the quest text."""

import json
from pathlib import Path
from typing import Dict

from khazad.screen.resolution import get_scale_factor, get_screen_resolution
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("LAYOUT")


def get_layout_file(mode: str) -> Path:
    """Where calibration saves the layout for ``mode``."""
    name = "layout_retail.json" if mode == "retail" else "layout_echoes.json"
    return ConfigManager.USER_DATA_DIR / name


def default_offsets(mode: str, scale: float) -> Dict[str, int]:
    """The distances of the standard interface, multiplied by ``scale``."""
    cfg = ConfigManager()
    if mode == "retail":
        defaults = {
            "CORNER_OFFSET_X": cfg.get_int(
                "DefaultRetailMode", "layout_corner_offset_x", fallback=11
            ),
            "CORNER_OFFSET_Y": cfg.get_int(
                "DefaultRetailMode", "layout_corner_offset_y", fallback=10
            ),
            "PADDING_INTERSECT_X": cfg.get_int(
                "DefaultRetailMode", "layout_padding_intersect_x", fallback=-10
            ),
            "PADDING_ICON_Y": cfg.get_int(
                "DefaultRetailMode", "layout_padding_icon_y", fallback=17
            ),
        }
    else:
        defaults = {
            "body_left_margin": cfg.get_int(
                "DefaultRetailOffsets", "body_left_margin", fallback=11
            ),
            "body_top_margin": cfg.get_int(
                "DefaultRetailOffsets", "body_top_margin", fallback=10
            ),
            "body_right_padding": cfg.get_int(
                "DefaultRetailOffsets", "body_right_padding", fallback=0
            ),
            "body_bottom_padding": cfg.get_int(
                "DefaultRetailOffsets", "body_bottom_padding", fallback=0
            ),
        }
    return {k: int(v * scale) for k, v in defaults.items()}


def load_user_config(mode: str) -> Dict:
    """
    Loads the calibrated configuration (offsets/NPC box) from the JSON file.

    If the layout file is missing, returns default offsets scaled to the
    current screen resolution so auto-detection works out-of-the-box.

    Parameters
    ----------
    mode : str
        Game mode.

    Returns
    -------
    dict
        User configuration data with 'offsets' key.
    """
    path = get_layout_file(mode)
    if path.exists():
        try:
            with open(path, "r") as f:
                config = json.load(f)
                if "offsets" in config:
                    # Scale offsets if the layout was calibrated at a different
                    # resolution than the current screen (e.g. calibrated at
                    # 1440p but now running at 1080p or 4K).
                    stored_res = config.get("resolution", "")
                    if stored_res:
                        try:
                            stored_w = int(stored_res.split("x")[0])
                            current_w = get_screen_resolution()[0]
                            if stored_w != current_w:
                                ratio = current_w / stored_w
                                config["offsets"] = {
                                    k: int(v * ratio)
                                    for k, v in config["offsets"].items()
                                }
                                log.info(
                                    f"📐 Scaled {mode} offsets by {ratio:.3f}x "
                                    f"(layout was {stored_res})"
                                )
                        except (ValueError, IndexError):
                            pass
                    return config
        except json.JSONDecodeError:
            pass

    offsets = default_offsets(mode, get_scale_factor())
    log.info(f"📐 No layout file for {mode} — using scaled default offsets: {offsets}")
    return {"offsets": offsets}
