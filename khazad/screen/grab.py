"""Takes the screenshot."""

from typing import Optional

import cv2
import numpy as np
from PIL import ImageGrab

from khazad.settings.logs import setup_logger

log = setup_logger("SCREEN")


def take_screenshot() -> Optional[np.ndarray]:
    """The whole screen in BGR. None, with a message in the log, when that fails."""
    try:
        screenshot = np.array(ImageGrab.grab())
    except Exception as e:  # Every system has its own errors here, and none may stop the program
        log.error(f"Could not take a screenshot: {e}")
        return None
    return cv2.cvtColor(screenshot, cv2.COLOR_RGB2BGR)
