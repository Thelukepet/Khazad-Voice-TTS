"""Which built-in Kokoro voice fits which race and gender."""

import random
from typing import Tuple

from khazad.voices.peoples import voice_group


class KokoroVoices:
    """Picks from the voices that come with Kokoro."""

    # The voices per voice group
    VOICES = {
        "man_male": [
            "am_echo",
            "am_eric",
            "am_fenrir",
            "am_liam",
            "am_onyx",
            "am_puck",
            "am_santa",
            "am_michael",
        ],
        "elf_male": ["am_onyx", "am_puck"],
        "dwarf_male": ["bm_daniel", "am_santa", "am_michael"],
        "hobbit_male": ["bm_fable", "bm_george", "bm_lewis"],
        "man_female": ["af_alloy", "af_aoede", "af_heart", "af_jessica"],
        "elf_female": ["af_bella", "af_kore", "af_nova"],
        "dwarf_female": ["af_river", "af_sarah"],
        "hobbit_female": ["af_sky", "bf_alice", "bf_emma", "bf_isabella", "bf_lily"],
    }

    def pick_voice(self, gender: str, race: str) -> Tuple[str, str]:
        """A random voice from the group that fits, or the narrator voice."""
        group = voice_group(gender, race)
        if group is None:
            return self.pick_default_voice()
        return random.choice(self.VOICES[group]), group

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
