"""How large the game draws its interface, compared with the shipped templates.

The game does not tell, and the size of the screen says little: on an ultrawide screen the interface is not wider. So
sizes are tried until the quest window is found, and the size that worked is remembered.
"""

from typing import Callable, List, Optional, Protocol, Tuple, TypeVar

import numpy as np

from khazad.screen.matching import best_match, resize
from khazad.screen.templates import load_default_templates
from khazad.settings.config import ConfigManager
from khazad.settings.files import read_json, save_json
from khazad.settings.logs import setup_logger

log = setup_logger("SCALE")

SEARCHED = [0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.15, 1.2, 1.25, 1.33, 1.4, 1.5, 1.6, 1.75, 2.0]

# A find with this score is not doubted
CLEAR = 0.7


class Found(Protocol):
    """What was found at one scale. ``score`` is that of the template that fits worst, from 0 to 1."""

    score: float


F = TypeVar("F", bound=Found)


def width_scale(width: int) -> float:
    """The scale when the interface grows with the width of the screen."""
    return width / ConfigManager().get_int("Detection", "base_resolution_x", fallback=2560)


def try_scales(mode: str, gray: np.ndarray, attempt: Callable[[float], Optional[F]], search: bool = True) -> Optional[F]:
    """Call ``attempt`` with one scale after another, until it finds the quest window without doubt.

    First the scale that worked before on a screen of this size, then the one from the width, then 1. All other scales
    come after that, and only with ``search``, because looking for them takes seconds.

    With a low sensitivity setting a wrong scale can seem to fit. So a find with a low score only counts when a search
    has found nothing better, now or earlier.

    Parameters
    ----------
    mode : str
        ``retail`` or ``echoes``.
    gray : np.ndarray
        The whole screenshot in grayscale.
    attempt : callable
        Gets a scale and returns what it found, or None.
    search : bool
        Also try the scales that are not known.

    Returns
    -------
    Found or None
        The first find that is not in doubt, otherwise the best one that a search has confirmed.
    """
    height, width = gray.shape
    remembered = _read_remembered().get(mode, {}).get(f"{width}x{height}")
    known = _known_scales(remembered, width)
    best = _best_find(known, attempt)
    if best and (best[0].score >= CLEAR or best[1] == remembered):
        found, scale = best
        if scale != known[0]:
            _remember(mode, width, height, scale)
        return found
    if not search:
        return None

    log.info("Looking for the quest window at every size. This takes a few seconds.")
    finds = [find for find in (best, _best_find(_likely_scales(mode, gray), attempt)) if find]
    if not finds:
        return None
    found, scale = max(finds, key=lambda find: find[0].score)
    if scale != remembered:
        _remember(mode, width, height, scale)
    return found


def _best_find(scales: List[float], attempt: Callable[[float], Optional[F]]) -> Optional[Tuple[F, float]]:
    """The first find that is not in doubt, otherwise the one with the best score. With its scale."""
    best = None
    for scale in scales:
        found = attempt(scale)
        if found and (best is None or found.score > best[0].score):
            best = found, scale
        if best and best[0].score >= CLEAR:
            break
    return best


def _known_scales(remembered: Optional[float], width: int) -> List[float]:
    scales = []
    for scale in (remembered, width_scale(width), 1.0):
        if scale and all(abs(scale - other) >= 0.01 for other in scales):
            scales.append(scale)
    return scales


def _likely_scales(mode: str, gray: np.ndarray) -> List[float]:
    """The three scales at which the templates fit best, best first.

    All scales are compared at half the size, which is four times as fast. The real size decides between the best.
    """
    half = resize(gray, 0.5)

    def fit(image: np.ndarray, scale: float) -> float:
        templates = load_default_templates(mode, scale) or {}
        return sum(best_match(image, template)[0] for template in templates.values())

    rough = sorted(SEARCHED, key=lambda scale: fit(half, scale / 2), reverse=True)
    return sorted(rough[:3], key=lambda scale: fit(gray, scale), reverse=True)


def _remembered_file():
    return ConfigManager.USER_DATA_DIR / "screen_scales.json"


def _read_remembered() -> dict:
    """``{mode: {"3440x1440": scale}}``, without anything that is not a usable scale."""
    try:
        content = read_json(_remembered_file()) or {}
    except OSError as error:
        log.warning(f"Could not read which size was found before: {error}")
        return {}
    return {
        mode: {size: s for size, s in sizes.items() if type(s) in (int, float) and SEARCHED[0] <= s <= 4}
        for mode, sizes in content.items()
        if isinstance(sizes, dict)
    }


def _remember(mode: str, width: int, height: int, scale: float) -> None:
    content = _read_remembered()
    content.setdefault(mode, {})[f"{width}x{height}"] = scale
    try:
        save_json(_remembered_file(), content)
    except OSError as error:  # The window was found, so reading goes on
        log.warning(f"Could not remember the size of the quest window: {error}")
    else:
        log.info(f"Interface size on a {width}x{height} screen: {scale:.2f}. This is tried first from now on.")
