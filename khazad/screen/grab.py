"""Takes the screenshot."""

from typing import Any, Tuple

import cv2
import numpy as np
from PIL import Image, ImageGrab

from khazad.screen.echoes import extract_echoes_areas
from khazad.settings.logs import setup_logger

log = setup_logger("SCREEN")


def capture_screen_areas(mode_prefix: str = "retail") -> Tuple[Any, Any]:
    """
    Captures screen and extracts areas based on mode.

    Parameters
    ----------
    mode_prefix : str
        Game mode ('retail' or 'echoes').

    Returns
    -------
    Tuple
        Retail: (Full_Screenshot_PIL, Full_Screenshot_NP)
        Echoes: (Quest_Body_PIL, NPC_Name_PIL, Quest_Title_PIL)
    """
    try:
        screenshot = ImageGrab.grab()
    except OSError:
        log.error("Failed to grab screen.")
        return None, None

    screenshot_np = np.array(screenshot)
    screenshot_np = cv2.cvtColor(screenshot_np, cv2.COLOR_RGB2BGR)

    if mode_prefix == "retail":
        return Image.fromarray(screenshot_np), screenshot_np

    elif mode_prefix == "echoes":
        return extract_echoes_areas(screenshot_np)

    return None, None
