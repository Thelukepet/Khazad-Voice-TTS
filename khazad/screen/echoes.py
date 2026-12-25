"""Finds the Echoes quest window in a screenshot and cuts out its title, text and NPC name."""

from typing import Dict, Optional, Tuple

import numpy as np
from PIL import Image

from khazad.screen.finding import QuestWindow, cut, find_window
from khazad.screen.layout import load_npc_box
from khazad.screen.matching import best_match
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("SCREEN")


def _locate(gray: np.ndarray, templates: Dict[str, np.ndarray], offsets: Dict[str, int]) -> Optional[QuestWindow]:
    """Look for the window with one set of templates and distances."""
    threshold = ConfigManager().get_float("Detection", "template_threshold", fallback=0.7)
    places = {}
    score = 1.0
    for key, template in templates.items():
        value, x, y = best_match(gray, template)
        if value < threshold:
            return None
        places[key] = x, y
        score = min(score, value)

    # The title is between the plants
    left, top = places["left_plant"]
    left += templates["left_plant"].shape[1]
    width = places["right_plant"][0] - left
    height = max(templates["left_plant"].shape[0], templates["right_plant"].shape[0])
    title = left, top, width, height

    x = places["tl_corner"][0] + offsets.get("body_left_margin", 0)
    y = places["tl_corner"][1] + offsets.get("body_top_margin", 0)
    right = places["br_corner"][0] - offsets.get("body_right_padding", 0)
    bottom = places["br_corner"][1] - offsets.get("body_bottom_padding", 0)
    text = x, y, right - x, bottom - y

    if min(*title[2:], *text[2:]) <= 0:
        return None
    return QuestWindow(title, text, score)


def extract_echoes_areas(
    full_img_np: np.ndarray, search: bool = True
) -> Tuple[Optional[Image.Image], Optional[Image.Image], Optional[Image.Image]]:
    """Cut out the quest text, the NPC name and the quest title.

    The title is separate from the text, because its font spoils the OCR of the text. The NPC name is in a fixed box,
    known from calibration.

    Parameters
    ----------
    full_img_np : np.ndarray
        The whole screenshot, in BGR.
    search : bool
        Also look at interface sizes that are not known to work. That takes seconds.

    Returns
    -------
    tuple
        (text, NPC name, title). All None when the window is not found. The name is black without calibration.
    """
    window = find_window("echoes", full_img_np, _locate, search)
    if window is None:
        log.warning("Echoes quest window not found.")
        return None, None, None

    box = load_npc_box()
    name = cut(full_img_np, box) if box else None
    if name is None:
        log.warning(
            "NPC name box is not calibrated - the NPC name cannot be read. Re-run the Echoes calibration with the "
            "black nameplate box visible."
        )
        name = Image.new("RGB", (200, 50))
    return cut(full_img_np, window.text), name, cut(full_img_np, window.title)
