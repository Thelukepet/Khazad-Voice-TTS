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

    # Keep the box on the screen
    width, height = min(body_w, w_img - body_x), min(body_h, h_img - body_y)
    if body_x < 0 or body_y < 0 or width <= 0 or height <= 0:
        log.warning(f"The box [{body_x}, {body_y}, {body_w}, {body_h}] is not on this screen. Calibrate static mode again.")
        return None
    body_w, body_h = width, height

    log.info(f"📦 Static mode: coordinates [{body_x}, {body_y}, {body_w}, {body_h}]")

    body_crop = full_img_np[body_y : body_y + body_h, body_x : body_x + body_w]
    return Image.fromarray(cv2.cvtColor(body_crop, cv2.COLOR_BGR2RGB))
