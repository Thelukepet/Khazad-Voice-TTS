"""Finds the retail quest window in a screenshot and cuts out its title and text."""

from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from khazad.screen.finding import Box, QuestWindow, cut, find_window
from khazad.screen.matching import (
    best_match,
    match_template_fallback,
    match_template_in_roi,
    match_template_in_roi_multiscale,
)
from khazad.screen.static_box import extract_static_box
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("SCREEN")

# > Fixed geometry of the quest-window skin, measured relative to the
# body's upper-left corner (stable across window positions and widths):
# the title bar sits 54px above the corner, its text starts 125px right
# of it, and the end leaf ornament sits 57px above the corner. The
# reference corner-template height (20px) scales the offsets to other
# resolutions.
CORNER_REF_HEIGHT = 20
_CORNER_TO_TITLE_DY = 54
_CORNER_TO_TITLE_TEXT_DX = 125
CORNER_TO_END_LEAF_DY = 57
_DEFAULT_TITLE_W = 670


def _locate(img_gray: np.ndarray, tmpls: Dict, offsets: Dict) -> Optional[QuestWindow]:
    """Look for the window with one set of templates and distances."""
    threshold = ConfigManager().get_float("Detection", "template_threshold", fallback=0.7)
    # Nothing is found without the corner, so a screen without a window costs one look
    corners = find_corners(img_gray, tmpls["corner"], threshold)
    if not corners:
        return None

    title = _title_between_leaves(img_gray, tmpls, threshold)
    found = (_locate_from(corner, title, img_gray, tmpls, offsets, threshold) for corner in corners)
    return next((window for window in found if window), None)


def find_corners(img_gray: np.ndarray, template: np.ndarray, threshold: float) -> List[Tuple[float, int, int]]:
    """Where the upper left corner of the body can be, best first: (score, x, y).

    The right side of the window has a corner that looks the same, and sometimes that one fits best. The real one is
    then on the same row, more to the left.
    """
    best = best_match(img_gray, template)
    _, x, y = best
    height, width = template.shape
    twin = match_template_in_roi(img_gray, template, 0, y - 4, x - width, height + 8)
    return [corner for corner in (best, twin) if corner[0] > threshold]


def _title_between_leaves(img_gray: np.ndarray, tmpls: Dict, template_threshold: float) -> Optional[Box]:
    """The title bar between its two leaf ornaments. None when they are covered or not on one line."""
    # Match Start Leaf (Title Bar)
    res_s = cv2.matchTemplate(img_gray, tmpls["start"], cv2.TM_CCOEFF_NORMED)
    _, val_s, _, loc_s = cv2.minMaxLoc(res_s)

    # Safety Net Fallback
    if val_s < template_threshold:
        val_s, bx, by = match_template_fallback(
            img_gray, tmpls["start"], template_threshold
        )
        if val_s >= template_threshold:
            loc_s = (bx, by)
    if val_s <= template_threshold:
        return None

    # Match End Leaf (Title Bar)
    res_e = cv2.matchTemplate(img_gray, tmpls["end"], cv2.TM_CCOEFF_NORMED)
    _, val_e, _, loc_e = cv2.minMaxLoc(res_e)

    # Safety Net Fallback
    if val_e < template_threshold:
        val_e, bx, by = match_template_fallback(
            img_gray, tmpls["end"], template_threshold
        )
        if val_e >= template_threshold:
            loc_e = (bx, by)

    if _debug_scores():
        log.debug(
            f"Template scores — start_leaf: {val_s:.3f}, end_leaf: {val_e:.3f} "
            f"(threshold: {template_threshold})"
        )

    if val_e <= template_threshold:
        return None

    title_x = loc_s[0] + tmpls["start"].shape[1]
    title_w = loc_e[0] - title_x
    # Both leaves must flank the same title bar at a plausible width.
    # A weak end-leaf match can land elsewhere on screen, producing
    # a negative width (empty crop -> cvtColor crash) or a garbage
    # crop - fall back to the corner anchor instead.
    leaf_dy = abs(loc_s[1] - loc_e[1])
    if title_w <= 50 or leaf_dy > 10:
        log.info(
            "Quest window: leaf geometry implausible "
            f"(title_w={title_w}, leaf_dy={leaf_dy}) - trying corner anchor"
        )
        return None
    return title_x, loc_s[1], title_w, tmpls["start"].shape[0]


def _title_above_corner(img_gray: np.ndarray, tmpls: Dict, cx: int, cy: int) -> Optional[Box]:
    """The title bar at its fixed place above the body corner.

    For when the leaf ornaments are occluded (e.g. by another UI panel
    overlapping the title bar) or matched only weakly at a wrong
    position: the window body is usually still intact, and its corner is
    the most stable template.
    """
    scale = tmpls["corner"].shape[0] / CORNER_REF_HEIGHT
    title_y = int(cy - _CORNER_TO_TITLE_DY * scale)
    title_x = int(cx + _CORNER_TO_TITLE_TEXT_DX * scale)

    # Right edge: re-search the end leaf in a horizontal band at its
    # expected height; a relaxed threshold tolerates partial occlusion
    band_y = int(cy - CORNER_TO_END_LEAF_DY * scale)
    val_e2, ex, _ = match_template_in_roi(
        img_gray,
        tmpls["end"],
        cx + int(150 * scale),
        band_y - 12,
        int(750 * scale),
        24 + tmpls["end"].shape[0],
    )
    title_w = ex - title_x if val_e2 >= 0.5 else int(_DEFAULT_TITLE_W * scale)
    if title_w <= 50:
        return None
    log.info("Quest window: title leaves occluded - geometry derived from corner anchor")
    return title_x, title_y, title_w, tmpls["start"].shape[0]


def _debug_scores() -> bool:
    return ConfigManager().get_bool("LogSettings", "debug_template_scores", fallback=False)


def _locate_from(
    corner: Tuple[float, int, int],
    title: Optional[Box],
    img_gray: np.ndarray,
    tmpls: Dict,
    offsets: Dict,
    template_threshold: float,
) -> Optional[QuestWindow]:
    """Look for the rest of the window, starting at this body corner: (score, x, y)."""
    h_img, w_img = img_gray.shape
    debug_scores = _debug_scores()
    val_c, cx, cy = corner
    if title is None:
        title = _title_above_corner(img_gray, tmpls, cx, cy)
        if title is None:
            return None
    elif cy < title[1] + title[3]:
        # The body is below the title
        title_bot = title[1] + title[3]
        val_c, cx, cy = match_template_in_roi(
            img_gray, tmpls["corner"], 0, title_bot, w_img, h_img - title_bot
        )
    if debug_scores:
        log.debug(
            f"Template scores — corner: {val_c:.3f} at ({cx}, {cy}) "
            f"(threshold: {template_threshold})"
        )

    if val_c <= template_threshold:
        return None

    # Match Intersection (Width) & Icon (Height). Both get a multi-scale
    # safety net: their ornament detail loses correlation under UI-scale
    # drift, so a single-scale miss must not reject an otherwise valid
    # window.
    val_int, ix, iy = match_template_in_roi(
        img_gray,
        tmpls["intersect"],
        cx + 50,
        cy - 20,
        w_img - (cx + 50),
        h_img - cy,
    )
    if val_int <= template_threshold:
        val_int, ix, iy = match_template_in_roi_multiscale(
            img_gray,
            tmpls["intersect"],
            cx + 50,
            cy - 20,
            w_img - (cx + 50),
            h_img - cy,
        )

    if val_int <= template_threshold:
        return None

    val_i, icx, icy = match_template_in_roi(
        img_gray,
        tmpls["icon"],
        0,
        cy + 50,
        w_img,
        h_img - (cy + 50),
    )
    if val_i <= template_threshold:
        val_i, icx, icy = match_template_in_roi_multiscale(
            img_gray,
            tmpls["icon"],
            0,
            cy + 50,
            w_img,
            h_img - (cy + 50),
        )

    if debug_scores:
        log.debug(
            f"Template scores — intersect: {val_int:.3f} at ({ix}, {iy}), "
            f"icon: {val_i:.3f} at ({icx}, {icy}) "
            f"(threshold: {template_threshold})"
        )

    if val_i <= template_threshold:
        return None

    # Apply Layout Offsets
    off_x = offsets.get("CORNER_OFFSET_X", 5)
    off_y = offsets.get("CORNER_OFFSET_Y", 5)
    pad_ix = offsets.get("PADDING_INTERSECT_X", 5)
    pad_iy = offsets.get("PADDING_ICON_Y", 5)

    body_x = cx + off_x
    body_y = cy + off_y
    body_w = (ix - pad_ix) - body_x
    body_h = (icy - pad_iy) - body_y

    # Validation
    if body_w <= 0 or body_h <= 0:
        return None

    if body_x + body_w > w_img:
        body_w = w_img - body_x
    if body_y + body_h > h_img:
        body_h = h_img - body_y

    if title[0] + title[2] <= 0 or title[1] + title[3] <= 0:
        return None

    return QuestWindow(
        title=title,
        text=(body_x, body_y, body_w, body_h),
        score=min(val_c, val_int, val_i),
    )


def extract_quest_areas(
    full_img_np: np.ndarray, search: bool = True
) -> Tuple[Optional[Image.Image], Optional[Image.Image]]:
    """
    Extracts the Quest Title and Body using the Retail logic.
    Supports both 'auto' (template matching) and 'static' (fixed box) modes.

    Modes
    -----
    - auto   : Template matching finds the quest window at any screen position.
               Triggered automatically by the NPC log watcher.
    - static : Fixed bounding box (QUEST_WINDOW_BOX). The user is responsible
               for keeping the quest window at the calibrated position.
               Triggered manually by the hotkey (middle mouse button).

    Parameters
    ----------
    full_img_np : np.ndarray
        Full screen screenshot in numpy array format (BGR).
    search : bool
        In auto mode, also look at interface sizes that are not known to work. That takes seconds.

    Returns
    -------
    Tuple[Image, Image]
        (Title Image, Body Image) or (None, None) if detection fails.
    """
    # --- STATIC MODE ---
    # Simple fixed-box extraction. Assumes the quest window has not moved
    # since calibration. The user triggers capture manually via hotkey.
    quest_window_mode = ConfigManager().get_str(
        "TTSSettings", "quest_window_mode", fallback="auto"
    )
    if quest_window_mode == "static":
        return None, extract_static_box(full_img_np)

    # --- AUTO MODE ---
    # Template matching finds the quest window anywhere on screen.
    # Returns (None, None) if the window is not visible. The log watcher
    # trigger means this only runs when an NPC interaction just happened,
    # so a miss simply means the window isn't open yet.
    window = find_window("retail", full_img_np, _locate, search)
    if window is None:
        log.info("Auto mode: Quest window not found on screen - skipping")
        return None, None
    return cut(full_img_np, window.title), cut(full_img_np, window.text)
