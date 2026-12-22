"""Which built-in Kokoro voice fits which race and gender."""

import random
from typing import Tuple


class KokoroVoices:
    """Picks from the voices that come with Kokoro."""

    # Voice mapping constants
    VOICES = {
        "man male": [
            "am_echo",
            "am_eric",
            "am_fenrir",
            "am_liam",
            "am_onyx",
            "am_puck",
            "am_santa",
            "am_michael",
        ],
        "elf male": ["am_onyx", "am_puck"],
        "dwarf male": ["bm_daniel", "am_santa", "am_michael"],
        "hobbit male": ["bm_fable", "bm_george", "bm_lewis"],
        "man female": ["af_alloy", "af_aoede", "af_heart", "af_jessica"],
        "elf female": ["af_bella", "af_kore", "af_nova"],
        "dwarf female": ["af_river", "af_sarah"],
        "hobbit female": ["af_sky", "bf_alice", "bf_emma", "bf_isabella", "bf_lily"],
    }

    RACE_MAP = {
        "Men": "man",
        "Man": "man",
        "Human": "man",
        "Beorning": "man",
        "Elf": "elf",
        "High Elf": "elf",
        "Dwarf": "dwarf",
        "Stout-axe": "dwarf",
        "Hobbit": "hobbit",
        "River Hobbit": "hobbit",
    }

    def pick_voice(self, gender: str, race: str) -> Tuple[str, str]:
        """
        Selects a predefined Kokoro voice profile based on race and gender.
        """
        g_clean = (gender or "male").lower().strip()
        r_clean = (race or "man").strip()

        r_key = self.RACE_MAP.get(r_clean, "man")

        if "narrator" in r_clean.lower() or "narrator" in g_clean.lower():
            return "am_echo", "narrator"

        key = f"{r_key} {g_clean}"

        if key in self.VOICES:
            voice = random.choice(self.VOICES[key])
            return voice, key

        return "am_echo", "fallback"

    def pick_narrator_voice(self) -> Tuple[str, str]:
        """
        Returns the dedicated narrator voice for narration lines.

        Returns
        -------
        tuple[str, str]
            (voice_id, category) for the narrator voice.
        """
        return "am_echo", "narrator"

    def pick_default_voice(self) -> Tuple[str, str]:
        """
        Returns the fallback voice for unknown NPCs.

        Returns
        -------
        tuple[str, str]
            (voice_id, category) for the default voice.
        """
        return "am_echo", "narrator"
