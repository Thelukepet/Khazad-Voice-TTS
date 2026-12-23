"""Runs the steps for one reading: read the screenshot, choose a voice, speak."""

from datetime import datetime
from typing import Callable, Optional

import numpy as np

from khazad.reading.quest_text import QuestText, QuestTextLine
from khazad.reading.reader import Reader, Reading
from khazad.reading.sentences import split_sentences
from khazad.settings.logs import setup_logger
from khazad.speech.speaker import Speaker
from khazad.voices.choosing import VoiceChooser

log = setup_logger("NARRATOR")


class NarratorEngine:
    """Reads the quest window in a screenshot aloud.

    Parameters
    ----------
    db : NPCDatabaseSQLite
        The quest and NPC database.
    tts_backend : TTSBackend
        The voice engine, Kokoro or OmniVoice.
    mode : str
        ``retail``, ``static`` or ``echoes``. Each mode has its own voice memory.
    voice_mix : bool
        When True, quoted dialogue uses the NPC voice and narration uses a narrator voice.
        Experimental feature.
    """

    def __init__(self, db, tts_backend, mode="echoes", voice_mix=False):
        self.reader = Reader(db, mode)
        self.voices = VoiceChooser(db, tts_backend, mode)
        self.speaker = Speaker(tts_backend, voice_mix)

    def stop(self):
        """Stop speaking at once."""
        self.speaker.stop()

    def read_aloud(
        self,
        image: np.ndarray,
        npc_name: Optional[str] = None,
        search: bool = True,
        wanted: Callable[[], bool] = lambda: True,
    ) -> Reading:
        """Read a screenshot (BGR) and speak the quest text. Returns when the speech has ended.

        The reading that is returned says whether a window was found and what was spoken.
        ``npc_name`` is the NPC that was clicked, when the mode knows it.
        Without ``search`` only the interface sizes that are known to work are tried, which is fast.
        ``wanted`` is asked just before the speech: recognizing takes time, and the user may have pressed the stop key.
        """
        reading = self.reader.read(image, npc_name, search)
        if not reading.window_found:
            log.info("Quest Window not found.")
        elif reading.text:
            voice = self.voices.choose(reading.npc_name or "Unknown")
            reading.spoken = self.speaker.speak(_quest_text(reading), voice, wanted)
        return reading


def _quest_text(reading: Reading) -> QuestText:
    """Split a reading into the sentences that are spoken one by one."""
    return QuestText(
        timestamp=datetime.now(),
        raw_ocr_text=reading.ocr_text,
        lines=[
            QuestTextLine(text=sentence, line_number=i, source=reading.source)
            for i, sentence in enumerate(split_sentences(reading.text))
        ],
        npc_name=reading.npc_name,
        quest_title=reading.title,
        source_label=reading.source_label,
    )
