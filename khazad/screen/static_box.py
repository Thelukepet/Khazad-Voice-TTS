"""Static mode: the quest text is in a fixed box on the screen."""

from typing import Optional

import cv2
import numpy as np
from PIL import Image

from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("SCREEN")


def extract_static_box(full_img_np: np.ndarray) -> Optional[Image.Image]:
    """Cut the calibrated box out of a screenshot (BGR). None when the box is not valid."""
    cfg = ConfigManager()
    h_img, w_img = full_img_np.shape[:2]
    body_x = cfg.get_int("TTSSettings", "quest_window_box_x", fallback=555)
    body_y = cfg.get_int("TTSSettings", "quest_window_box_y", fallback=380)
    body_w = cfg.get_int("TTSSettings", "quest_window_width", fallback=425)
    body_h = cfg.get_int("TTSSettings", "quest_window_height", fallback=539)

    if body_x < 0 or body_y < 0 or body_w <= 0 or body_h <= 0:
        box = [body_x, body_y, body_w, body_h]
        log.warning(f"Invalid QUEST_WINDOW_BOX coordinates: {box}")
        return None

    # Clamp to screen bounds to prevent crashes
    if body_x + body_w > w_img:
        body_w = w_img - body_x
    if body_y + body_h > h_img:
        body_h = h_img - body_y

    log.info(f"📦 Static mode: coordinates [{body_x}, {body_y}, {body_w}, {body_h}]")

    body_crop = full_img_np[body_y : body_y + body_h, body_x : body_x + body_w]
    return Image.fromarray(cv2.cvtColor(body_crop, cv2.COLOR_BGR2RGB))
