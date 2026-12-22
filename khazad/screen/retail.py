"""Finds the retail quest window in a screenshot and cuts out its title and text."""

from typing import Dict, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from khazad.screen.layout import load_user_config
from khazad.screen.matching import (
    match_template_fallback,
    match_template_in_roi,
    match_template_in_roi_multiscale,
)
from khazad.screen.static_box import extract_static_box
from khazad.screen.templates import load_user_templates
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


def _extract_retail_auto(
    img_gray: np.ndarray,
    full_img_np: np.ndarray,
    tmpls: Dict,
    offsets: Dict,
    h_img: int,
    w_img: int,
) -> Tuple[Optional[Image.Image], Optional[Image.Image]]:
    """
    Core auto-detection logic for retail quest window extraction.
    """
    cfg = ConfigManager()
    template_threshold = cfg.get_float("Detection", "template_threshold", fallback=0.7)
    debug_scores = cfg.get_bool("LogSettings", "debug_template_scores", fallback=False)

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

    if debug_scores:
        log.debug(
            f"Template scores — start_leaf: {val_s:.3f}, end_leaf: {val_e:.3f} "
            f"(threshold: {template_threshold})"
        )

    # Fallback when the leaf ornaments are occluded (e.g. by another UI
    # panel overlapping the title bar) or matched only weakly at a wrong
    # position: the window body is usually still intact, so anchor on the
    # body corner - the most stable template - and derive the title bar
    # geometry from the fixed skin offsets.
    corner_anchor = None

    # Title geometry from the leaf ornaments, when both matched well
    leaf_ok = val_s > template_threshold and val_e > template_threshold
    if leaf_ok:
        w_start = tmpls["start"].shape[1]
        title_x = loc_s[0] + w_start
        title_y = loc_s[1]
        title_w = loc_e[0] - title_x
        title_h = tmpls["start"].shape[0]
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
            leaf_ok = False

    if not leaf_ok:
        val_c, cx, cy = match_template_in_roi(
            img_gray, tmpls["corner"], 0, 0, w_img, h_img
        )
        if val_c <= template_threshold:
            return None, None

        scale = tmpls["corner"].shape[0] / CORNER_REF_HEIGHT
        title_h = tmpls["start"].shape[0]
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
        title_w = (
            ex - title_x if val_e2 >= 0.5 else int(_DEFAULT_TITLE_W * scale)
        )
        if title_w <= 50:
            return None, None
        log.info(
            "Quest window: title leaves occluded - geometry derived from corner anchor"
        )
        corner_anchor = (val_c, cx, cy)

    title_bot = title_y + title_h

    # Match Corner (Body Top-Left) — search strictly below title
    if corner_anchor is None:
        val_c, cx, cy = match_template_in_roi(
            img_gray, tmpls["corner"], 0, title_bot, w_img, h_img - title_bot
        )
    else:
        val_c, cx, cy = corner_anchor

    if debug_scores:
        log.debug(
            f"Template scores — corner: {val_c:.3f} at ({cx}, {cy}) "
            f"(threshold: {template_threshold})"
        )

    if val_c <= template_threshold:
        return None, None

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

    if val_int <= template_threshold or val_i <= template_threshold:
        return None, None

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
        return None, None

    if body_x + body_w > w_img:
        body_w = w_img - body_x
    if body_y + body_h > h_img:
        body_h = h_img - body_y

    # Crop
    title_crop = full_img_np[title_y : title_y + title_h, title_x : title_x + title_w]
    body_crop = full_img_np[body_y : body_y + body_h, body_x : body_x + body_w]

    return (
        Image.fromarray(cv2.cvtColor(title_crop, cv2.COLOR_BGR2RGB)),
        Image.fromarray(cv2.cvtColor(body_crop, cv2.COLOR_BGR2RGB)),
    )


def extract_quest_areas(
    full_img_np: np.ndarray,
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

    Returns
    -------
    Tuple[Image, Image]
        (Title Image, Body Image) or (None, None) if detection fails.
    """
    if len(full_img_np.shape) == 3:
        img_gray = cv2.cvtColor(full_img_np, cv2.COLOR_BGR2GRAY)
    else:
        img_gray = full_img_np

    h_img, w_img = img_gray.shape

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
    tmpls = load_user_templates("retail")
    config = load_user_config("retail")
    offsets = config.get("offsets", {}) if "offsets" in config else config

    if not tmpls or not offsets:
        log.warning(
            "Retail calibration missing. Calibrate from a screenshot "
            "via the Voice Lab."
        )
        return None, None

    result = _extract_retail_auto(img_gray, full_img_np, tmpls, offsets, h_img, w_img)
    if result == (None, None):
        log.info("Auto mode: Quest window not found on screen - skipping")
    return result
