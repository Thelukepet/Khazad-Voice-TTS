"""Finding a template in a picture."""

from typing import Tuple

import cv2
import numpy as np


def resize(picture: np.ndarray, scale: float) -> np.ndarray:
    """The picture ``scale`` times as large. As it is when that makes no real difference."""
    if abs(scale - 1.0) < 0.01:
        return picture
    height, width = picture.shape[:2]
    return cv2.resize(
        picture,
        (max(5, int(width * scale)), max(5, int(height * scale))),
        interpolation=cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC,
    )


def best_match(img_gray: np.ndarray, template: np.ndarray) -> Tuple[float, int, int]:
    """Where the template fits best in the whole picture: (score, x, y)."""
    height, width = img_gray.shape
    return match_template_in_roi(img_gray, template, 0, 0, width, height)


def match_template_fallback(
    img_gray: np.ndarray,
    template: np.ndarray,
    base_threshold: float = 0.5,
) -> Tuple[float, int, int]:
    """
    Tries template matching at multiple scale factors around the computed one.
    Returns the best match found.

    Used as a safety net when the initial single-scale match fails.
    Scale sweep: [0.85, 0.90, 0.95, 1.00, 1.05, 1.10, 1.15]
    Threshold relaxes by 0.05 each iteration.

    Parameters
    ----------
    img_gray : np.ndarray
        Source grayscale image.
    template : np.ndarray
        Template image (already scaled to detected resolution).
    base_threshold : float
        Starting match threshold.

    Returns
    -------
    Tuple[float, int, int]
        (max_val, match_x, match_y). Returns (0.0, 0, 0) if nothing matches.
    """
    h, w = template.shape[:2]
    img_h, img_w = img_gray.shape

    best_val = 0.0
    best_x, best_y = 0, 0

    for scale in [0.85, 0.90, 0.95, 1.00, 1.05, 1.10, 1.15]:
        new_w = max(5, int(w * scale))
        new_h = max(5, int(h * scale))

        if new_w > img_w or new_h > img_h:
            continue

        interpolation = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
        scaled_tmpl = cv2.resize(template, (new_w, new_h), interpolation=interpolation)

        result = cv2.matchTemplate(img_gray, scaled_tmpl, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        if max_val > best_val:
            best_val = max_val
            best_x, best_y = max_loc

        # Early exit if we already have a strong match
        if max_val >= base_threshold:
            break

    return best_val, best_x, best_y


def match_template_in_roi_multiscale(
    img_gray: np.ndarray, template: np.ndarray, x: int, y: int, w: int, h: int
) -> Tuple[float, int, int]:
    """
    Multi-scale variant of :func:`match_template_in_roi`.

    Tries the template at several scale factors (0.85 - 1.15) and returns
    the best match. Used as a safety net for UI-scale differences: the
    intricate intersect/icon ornaments lose correlation quickly when
    their rendering scale drifts from the calibrated template scale,
    while the leaf and corner ornaments stay matchable.

    Parameters are the same as :func:`match_template_in_roi`; returns
    (max_val, match_x, match_y) of the best scale.
    """
    best_val, best_x, best_y = 0.0, 0, 0
    th, tw = template.shape[:2]

    for scale in [0.85, 0.90, 0.95, 1.00, 1.05, 1.10, 1.15]:
        new_w = max(5, int(tw * scale))
        new_h = max(5, int(th * scale))
        interpolation = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
        scaled = cv2.resize(template, (new_w, new_h), interpolation=interpolation)
        val, mx, my = match_template_in_roi(img_gray, scaled, x, y, w, h)
        if val > best_val:
            best_val, best_x, best_y = val, mx, my
        if val >= 0.99:
            break
    return best_val, best_x, best_y


def match_template_in_roi(
    img_gray: np.ndarray, template: np.ndarray, x: int, y: int, w: int, h: int
) -> Tuple[float, int, int]:
    """
    Performs template matching within a specific Region of Interest (ROI).

    Parameters
    ----------
    img_gray : np.ndarray
        Source grayscale image.
    template : np.ndarray
        Template image to match.
    x, y, w, h : int
        ROI coordinates.

    Returns
    -------
    Tuple[float, int, int]
        (max_val, match_x, match_y).
    """
    img_h, img_w = img_gray.shape
    x, y = int(max(0, x)), int(max(0, y))
    w, h = int(min(w, img_w - x)), int(min(h, img_h - y))

    if w < template.shape[1] or h < template.shape[0]:
        return 0.0, 0, 0

    roi = img_gray[y : y + h, x : x + w]
    res = cv2.matchTemplate(roi, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(res)
    return max_val, x + max_loc[0], y + max_loc[1]
