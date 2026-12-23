"""The one path from a screenshot to the text that is spoken."""

from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np
from PIL import Image
from rapidfuzz import fuzz

from khazad.quests.database import MINIMUM_SCORE
from khazad.reading.ocr import run_nameplate_ocr, run_ocr, run_title_ocr_candidates
from khazad.reading.quest_text import TextSourceType
from khazad.screen.echoes import extract_echoes_areas
from khazad.screen.retail import extract_quest_areas
from khazad.screen.static_box import extract_static_box
from khazad.settings.logs import setup_logger

log = setup_logger("READER")

# How well database text must fit the OCR text to be spoken instead of it. Echoes has its own wording for
# many quests: at 0.69 it was the right passage, with other sentences than on the screen.
SPOKEN_FROM = {"retail": MINIMUM_SCORE, "static": MINIMUM_SCORE, "echoes": 0.85}

# The name that static mode gives when no NPC was clicked
NOBODY_CLICKED = "[MANUAL]"


@dataclass
class Crops:
    """The parts cut out of the screenshot. None for a part that was not found."""

    title: Optional[Image.Image] = None
    text: Optional[Image.Image] = None
    name: Optional[Image.Image] = None


@dataclass
class Reading:
    """The result for one screenshot.

    Attributes
    ----------
    crops : Crops
        The pictures that were read.
    title_candidates : list[str]
        What OCR made of the title, one for each colour pass with another result.
    title : str, optional
        The title of the quest in the database. None when no quest fits.
    ocr_text : str
        What OCR made of the quest text.
    text : str
        The text to speak. Empty when there is nothing to read.
    source : TextSourceType
        Where ``text`` came from.
    score : float, optional
        How well the database text fits the OCR text, from 0 to 1. None for OCR text.
    text_type : str
        The kind of database text, such as ``bestower`` or ``dialog``.
    player_name : str
        The name of the character in the database text.
    nameplate : str, optional
        What OCR made of the NPC name on the screen. None when the mode does not read it.
    npc_name : str, optional
        Who speaks: from the database, else the nameplate or the name given to the reader.
    spoken : bool
        The text was spoken, at least in part. Set by the narrator.
    """

    crops: Crops = field(default_factory=Crops)
    title_candidates: List[str] = field(default_factory=list)
    title: Optional[str] = None
    ocr_text: str = ""
    text: str = ""
    source: TextSourceType = TextSourceType.OCR
    score: Optional[float] = None
    text_type: str = ""
    player_name: str = ""
    nameplate: Optional[str] = None
    npc_name: Optional[str] = None
    spoken: bool = False

    @property
    def window_found(self) -> bool:
        return self.crops.text is not None

    @property
    def title_ocr(self) -> str:
        """The OCR reading that looks most like the title. The first one when no quest fits."""
        title = (self.title or "").lower()
        return max(self.title_candidates, key=lambda c: fuzz.ratio(c.lower(), title), default="")

    @property
    def source_label(self) -> str:
        """The source in words, for the log."""
        return "OCR" if self.score is None else f"OfflineDB ({self.score:.0%})"


class Reader:
    """Reads the quest window in a screenshot.

    Parameters
    ----------
    db : NPCDatabaseSQLite
        The quest and NPC database.
    mode : str
        ``retail``, ``static`` or ``echoes``.
    """

    def __init__(self, db, mode: str):
        self.db = db
        self.mode = mode

    def read(self, image: np.ndarray, npc_name: Optional[str] = None, search: bool = True) -> Reading:
        """Find the quest window, read it with OCR, and look for the same text in the database.

        Parameters
        ----------
        image : np.ndarray
            The whole screenshot, in BGR.
        npc_name : str, optional
            The NPC that was clicked, when the mode knows it.
        search : bool
            Also look for the window at interface sizes that are not known to work. That takes seconds.
        """
        reading = Reading(crops=self._find_window(image, search), npc_name=npc_name)
        crops = reading.crops
        if not reading.window_found:
            return reading

        if crops.name is not None:
            reading.nameplate = run_nameplate_ocr(crops.name)
            reading.npc_name = reading.nameplate or npc_name
            log.info(f"NPC Name: '{reading.nameplate}'")

        reading.title_candidates = self._read_title(crops)
        reading.title = self.db.find_title(reading.title_candidates)
        log.info(f"Quest Title candidates: {reading.title_candidates}")

        reading.ocr_text = reading.text = " ".join(
            run_ocr(crops.text, objective_below=self.mode == "echoes")
        )
        if not reading.text:
            log.warning("Quest body OCR empty.")
            return reading

        match = None
        if reading.title:
            clicked = None if reading.npc_name == NOBODY_CLICKED else reading.npc_name
            match = self.db.match_quest_text(reading.title, reading.ocr_text, clicked)
        if match:
            reading.title = match["title"]
            if match["score"] >= SPOKEN_FROM[self.mode]:
                reading.text = match["text"]
                reading.source = TextSourceType.OFFLINE_DB
                reading.score = match["score"]
                reading.text_type = match["text_type"]
                reading.player_name = match["player_name"]
                reading.npc_name = match["npc_name"] or reading.npc_name
            else:
                # The right passage in other words: only who says it is useful
                reading.npc_name = reading.npc_name or match["npc_name"]
        log.info(f"Source: {reading.source_label}")
        return reading

    def _find_window(self, image: np.ndarray, search: bool) -> Crops:
        if self.mode == "echoes":
            text, name, title = extract_echoes_areas(image, search)
            return Crops(title=title, text=text, name=name)
        if self.mode == "static":
            return Crops(text=extract_static_box(image))
        title, text = extract_quest_areas(image, search)
        return Crops(title=title, text=text)

    def _read_title(self, crops: Crops) -> List[str]:
        candidates = run_title_ocr_candidates(crops.title) if crops.title is not None else []
        if not candidates and self.mode == "echoes":
            # Without a readable title bar, try the first line of the text
            candidates = run_title_ocr_candidates(crops.text)
        return candidates
