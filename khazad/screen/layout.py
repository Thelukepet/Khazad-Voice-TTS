"""Layout: the distances between the templates and the quest text."""

from pathlib import Path
from typing import Dict, Optional, Tuple

from khazad.screen.scales import width_scale
from khazad.settings.config import ConfigManager
from khazad.settings.files import read_json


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


def own_offsets(mode: str, width: int) -> Dict[str, int]:
    """The distances from the user's own calibration.

    They are not scaled, because the user's own templates are not scaled either. Without a saved layout these are the
    standard distances for a screenshot of this width.
    """
    layout = read_json(get_layout_file(mode)) or {}
    return layout.get("offsets") or default_offsets(mode, width_scale(width))


def load_npc_box() -> Optional[Tuple[int, int, int, int]]:
    """Where the NPC name is on the Echoes screen: x, y, width, height. None when that is not calibrated."""
    box = (read_json(get_layout_file("echoes")) or {}).get("npc_box")
    if not isinstance(box, list) or len(box) != 4 or any(type(side) is not int for side in box):
        return None
    return tuple(box) if box[2] > 0 and box[3] > 0 else None


# The box in the settings before a calibration: x, y, width, height
_STANDARD_BOX = (555, 380, 425, 539)


def static_box() -> tuple[int, ...]:
    """The box of static mode, as (x, y, width, height)."""
    names = ("quest_window_box_x", "quest_window_box_y", "quest_window_width", "quest_window_height")
    return tuple(
        ConfigManager().get_int("TTSSettings", name, fallback=standard)
        for name, standard in zip(names, _STANDARD_BOX)
    )


def static_box_is_drawn() -> bool:
    """Whether the user has drawn a box."""
    return static_box() != _STANDARD_BOX
