"""Screenshot-based pipeline test for the Voice Lab.

Has the reader of the narrator read an uploaded screenshot and reports exactly what the narrator
would say - so a user can verify the app works on their system without starting the game.

The heavy database is loaded lazily and shared across runs.
"""

from typing import Any, Dict, Tuple

import cv2
import numpy as np

from khazad.reading.quest_text import TextSourceType
from khazad.reading.reader import Reader, Reading

# Lazily created shared database (loading takes a few seconds)
_DB = None


def _get_db():
    global _DB
    if _DB is None:
        from khazad.quests.database import NPCDatabaseSQLite

        _DB = NPCDatabaseSQLite()
    return _DB


def run_test(img_rgb: np.ndarray, mode: str = "retail") -> Dict[str, Any]:
    """Read a screenshot as the narrator does.

    Parameters
    ----------
    img_rgb : np.ndarray
        Screenshot as HxWx3 RGB array (as provided by Gradio).
    mode : str
        Game mode: ``retail`` or ``echoes``.

    Returns
    -------
    dict
        ``verdict`` (short status string), ``title_ocr``, ``resolved_title``,
        ``body_score``, ``text_type``, ``narrated_text``, ``player_name``,
        ``npc_name``, ``npc_name_ocr``, ``title_crop`` / ``body_crop``
        (PIL images or None), ``error``.
    """
    try:
        reading = Reader(_get_db(), mode).read(cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR))
        verdict, error = _judge(reading, mode)
    except Exception as e:
        reading, verdict, error = Reading(), "ERROR", str(e)

    return {
        "verdict": verdict,
        "error": error,
        "title_ocr": reading.title_ocr,
        "resolved_title": reading.title or "",
        "body_score": reading.score,
        "text_type": reading.text_type,
        "narrated_text": reading.text,
        "player_name": reading.player_name,
        "npc_name": reading.npc_name or "",
        "npc_name_ocr": reading.nameplate,
        "title_crop": reading.crops.title,
        "body_crop": reading.crops.text,
    }


def _judge(reading: Reading, mode: str) -> Tuple[str, str]:
    """A short verdict on a reading, and what the user should know about it."""
    if not reading.window_found:
        if mode == "echoes":
            return "NO WINDOW", (
                "No quest window was found. Echoes mode requires a calibrated "
                "layout - run the Echoes calibration first."
            )
        return "NO WINDOW", (
            "No quest window was found on the screenshot. Make sure the "
            "quest window is fully visible and not covered by other panels."
        )
    if not reading.text:
        return "NO TEXT", (
            "The quest window was found, but no text could be read in it. "
            "The narrator will say nothing."
        )
    if reading.source is TextSourceType.OFFLINE_DB:
        return "OK", ""
    if reading.title is None:
        return "TITLE NOT RECOGNIZED", (
            "The quest window was found, but the title could not be matched "
            "to a quest in the database. The narrator will read the raw OCR "
            "text instead of pristine database text."
        )
    return "BODY NOT MATCHED", (
        "The quest was recognized, but the shown text was not found "
        "among its passages in the database. The narrator will read the raw "
        "OCR text instead."
    )
