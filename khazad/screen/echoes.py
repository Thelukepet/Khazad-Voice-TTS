"""Finds the Echoes quest window in a screenshot and cuts out its title, text and NPC name."""

from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from khazad.screen.layout import load_user_config
from khazad.screen.templates import load_user_templates
from khazad.settings.logs import setup_logger

log = setup_logger("SCREEN")


def extract_echoes_areas(
    full_img_np: np.ndarray,
) -> Tuple[Optional[Image.Image], Optional[Image.Image], Optional[Image.Image]]:
    """
    Extracts Quest Body, NPC Name and Quest Title using Echoes (Classic)
    logic.
    1. Anchors (Plants, Corners).
    2. Margins (Calibrated).
    3. Static NPC Box.
    4. Title bar between the plants (for quest-title OCR).

    Parameters
    ----------
    full_img_np : np.ndarray
        Screenshot.

    Returns
    -------
    Tuple[Optional[Image], Optional[Image], Optional[Image]]
        (Quest Body Image, NPC Name Image, Quest Title Image). The
        title bar is returned separately so the title font never
        contaminates body OCR.
    """
    img_gray = cv2.cvtColor(full_img_np, cv2.COLOR_BGR2GRAY)

    # 1. Load Data
    tmpls = load_user_templates("echoes")
    config = load_user_config("echoes")

    if not tmpls or not config:
        log.warning(
            "Echoes calibration missing. Calibrate from a screenshot "
            "via the Voice Lab."
        )
        return None, None, None

    offsets = config.get("offsets", {})
    npc_box = config.get("npc_box", [0, 0, 0, 0])

    # 2. Find Anchors
    def find_best(tmpl):
        res = cv2.matchTemplate(img_gray, tmpl, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        return max_loc, max_val

    pos_lp, val_lp = find_best(tmpls["left_plant"])
    pos_rp, val_rp = find_best(tmpls["right_plant"])
    pos_tl, val_tl = find_best(tmpls["tl_corner"])
    pos_br, val_br = find_best(tmpls["br_corner"])

    if any(v < 0.7 for v in [val_lp, val_rp, val_tl, val_br]):
        log.warning("Anchors not found in Echoes mode.")
        return None, None, None

    # 3. Quest Title bar (between the plants) - used for title OCR,
    #    kept out of the body image (different font contaminates OCR).
    tx = pos_lp[0] + tmpls["left_plant"].shape[1]
    ty = pos_lp[1]
    tw = pos_rp[0] - tx
    th = max(tmpls["left_plant"].shape[0], tmpls["right_plant"].shape[0])

    # 4. Calculate Quest Body
    bx = pos_tl[0] + offsets.get("body_left_margin", 0)
    by = pos_tl[1] + offsets.get("body_top_margin", 0)
    bx_end = pos_br[0] - offsets.get("body_right_padding", 0)
    by_end = pos_br[1] - offsets.get("body_bottom_padding", 0)

    bw = bx_end - bx
    bh = by_end - by

    # 5. Crop
    try:
        # Body
        crop_body = full_img_np[by : by + bh, bx : bx + bw]

        # NPC (Static)
        nx, ny, nw, nh = npc_box
        if nw > 0 and nh > 0:
            crop_npc = full_img_np[ny : ny + nh, nx : nx + nw]
        else:
            log.warning(
                "NPC name box is not calibrated - the NPC name cannot "
                "be read. Re-run the Echoes calibration with the black "
                "nameplate box visible."
            )
            crop_npc = np.zeros((50, 200, 3), dtype=np.uint8)

        # Title bar
        crop_title = full_img_np[ty : ty + th, tx : tx + tw]

        # Body stays separate from the title (different font): stitching
        # them into one image causes cross-contamination and garbage text.
        return (
            Image.fromarray(cv2.cvtColor(crop_body, cv2.COLOR_BGR2RGB)),
            Image.fromarray(cv2.cvtColor(crop_npc, cv2.COLOR_BGR2RGB)),
            Image.fromarray(cv2.cvtColor(crop_title, cv2.COLOR_BGR2RGB)),
        )

    except Exception as e:
        log.error(f"Echoes Crop Error: {e}")
        return None, None, None
