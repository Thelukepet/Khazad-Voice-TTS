"""Finds the quest window in a screenshot, on a screen of any size."""

from dataclasses import dataclass
from typing import Callable, Dict, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from khazad.screen.layout import default_offsets, own_offsets
from khazad.screen.scales import try_scales
from khazad.screen.templates import load_default_templates, load_own_templates

Box = Tuple[int, int, int, int]  # x, y, width, height


@dataclass
class QuestWindow:
    """Where the title and the text are. ``score`` is that of the template that fits worst."""

    title: Box
    text: Box
    score: float


# Looks with one set of templates and distances
Locate = Callable[[np.ndarray, Dict[str, np.ndarray], Dict[str, int]], Optional[QuestWindow]]


def find_window(mode: str, image: np.ndarray, locate: Locate, search: bool = True) -> Optional[QuestWindow]:
    """Find the quest window with the user's own templates, and otherwise with the shipped ones.

    Parameters
    ----------
    mode : str
        ``retail`` or ``echoes``.
    image : np.ndarray
        The whole screenshot, in BGR.
    locate : callable
        Looks for the window of this mode.
    search : bool
        Also look at sizes that are not known to work. That takes seconds.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    own = load_own_templates(mode)
    if own and (window := locate(gray, own, own_offsets(mode, gray.shape[1]))):
        return window

    def attempt(scale: float) -> Optional[QuestWindow]:
        templates = load_default_templates(mode, scale)
        return locate(gray, templates, default_offsets(mode, scale)) if templates else None

    return try_scales(mode, gray, attempt, search)


def cut(image: np.ndarray, box: Box) -> Optional[Image.Image]:
    """This part of a BGR picture. None when nothing of it is in the picture."""
    x, y, width, height = box
    part = image[max(0, y) : max(0, y + height), max(0, x) : max(0, x + width)]
    return Image.fromarray(cv2.cvtColor(part, cv2.COLOR_BGR2RGB)) if part.size else None
