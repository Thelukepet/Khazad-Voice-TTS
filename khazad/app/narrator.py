"""Runs the steps for one reading: find the window, read it, look it up, choose a voice, speak."""

from datetime import datetime

import nltk

from khazad.reading.ocr import (
    run_first_title_ocr,
    run_nameplate_ocr,
    run_ocr,
    run_title_ocr_candidates,
)
from khazad.reading.quest_text import QuestText, QuestTextLine, TextSourceType
from khazad.screen.retail import extract_quest_areas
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
        self.db = db
        self.voices = VoiceChooser(db, tts_backend, mode)
        self.speaker = Speaker(tts_backend, voice_mix)

    def stop(self):
        """Stop speaking at once."""
        self.speaker.stop()

    def process_capture(self, quest_img_pil, name_img_pil, title_img_pil=None):
        """
        Handles the 'Echoes' (Classic) mode workflow.

        Reads the NPC name, quest title and quest body via OCR, then
        tries to match the OCR text against the offline quest database
        for pristine text. Falls back to raw OCR if no match is found.
        """
        log.info("Reading NPC Name...")
        npc_name = run_nameplate_ocr(name_img_pil) or "Unknown"
        log.info(f"NPC Name: '{npc_name}'")

        # OCR the body (always needed)
        log.info("Reading Quest Text...")
        sentences = run_ocr(quest_img_pil)
        if not sentences:
            log.warning("No quest text found.")
            return

        full_ocr_text = " ".join(sentences)

        # Quest title: read the title bar between the plants when the
        # capture provides one; fall back to the first line of the body.
        quest_title = run_first_title_ocr([title_img_pil, quest_img_pil]) or None

        # Try DB match
        source_label = "OCR"
        source_type = TextSourceType.OCR
        final_text = full_ocr_text
        db_npc = None

        if quest_title:
            db_match = self.db.match_quest_text(quest_title, full_ocr_text)
            if db_match:
                final_text = db_match["text"]
                db_npc = db_match["npc_name"]
                source_label = f"OfflineDB ({db_match['score']:.0%})"
                source_type = TextSourceType.OFFLINE_DB

        # Build QuestText
        final_sentences = nltk.sent_tokenize(final_text)
        quest_text = QuestText(
            timestamp=datetime.now(),
            raw_ocr_text=full_ocr_text,
            lines=[
                QuestTextLine(
                    text=s,
                    line_number=i,
                    source=source_type,
                )
                for i, s in enumerate(final_sentences)
            ],
            npc_name=db_npc or npc_name,
            quest_title=quest_title,
            source_label=source_label,
        )

        log.info(f"Source: {source_label}")
        voice_selection = self.voices.choose(db_npc or npc_name)
        self.speaker.speak(quest_text, voice_selection)

    def process_retail(self, _, full_screen_np, npc_name):
        """
        Handles the 'Retail' (Live) mode workflow.

        1. Extracts Title/Body using calibrated layout.
        2. OCR on body (always).
        3. Tries offline DB fuzzy match to get pristine text.
        4. Falls back to raw OCR if DB misses.
        5. Queues text for TTS.
        """
        log.info(f"Detecting Quest Window for: {npc_name}...")

        # Returns True when playback was produced, False when the quest
        # window could not be extracted (caller must NOT treat that as
        # a played NPC - see the trigger logic in modes.py).
        # 1. Extraction
        title_pil, body_pil = extract_quest_areas(full_screen_np)
        if not body_pil:
            log.info("NPC in log, but valid Quest Window not found.")
            return False

        # 2. OCR Title + Body (always). The title is read across several
        # channel/threshold passes (quest titles are level-coloured) and
        # the database picks the most plausible reading.
        quest_title = None
        if title_pil is not None:
            candidates = run_title_ocr_candidates(title_pil)
            _, quest_title = self.db.resolve_quest_id_best(candidates)
            log.info(f"Quest Title candidates: {candidates}")

        ocr_sentences = run_ocr(body_pil)
        if not ocr_sentences:
            log.warning("Quest body OCR empty.")
            return

        full_ocr_text = " ".join(ocr_sentences)
        final_text = full_ocr_text
        source_label = "OCR (Default)"
        source_type = TextSourceType.OCR
        db_npc = None

        # 3. Try Offline DB (instant, local fuzzy match)
        if quest_title:
            db_match = self.db.match_quest_text(quest_title, full_ocr_text)
            if db_match:
                final_text = db_match["text"]
                db_npc = db_match["npc_name"]
                source_label = f"OfflineDB ({db_match['score']:.0%})"
                source_type = TextSourceType.OFFLINE_DB
                log.info(f"Source: {source_label}")

        if source_type == TextSourceType.OCR:
            log.info(f"Source: {source_label}")

        # 4. Build QuestText model
        final_sentences = nltk.sent_tokenize(final_text)
        quest_text = QuestText(
            timestamp=datetime.now(),
            raw_ocr_text=full_ocr_text,
            lines=[
                QuestTextLine(
                    text=s,
                    line_number=i,
                    source=source_type,
                )
                for i, s in enumerate(final_sentences)
            ],
            npc_name=db_npc or npc_name,
            quest_title=quest_title,
            source_label=source_label,
        )

        # 5. Playback
        voice_selection = self.voices.choose(db_npc or npc_name)
        self.speaker.speak(quest_text, voice_selection)
        return True
