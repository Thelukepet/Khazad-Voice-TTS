"""Which recorded voice OmniVoice imitates for which race and gender."""

import random
from pathlib import Path
from typing import Dict, List, Tuple

from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger
from khazad.voices.peoples import gender_of, voice_group

log = setup_logger("VOICES")


class ClonedVoices:
    """Picks from the recordings in the voice library.

    Attributes
    ----------
    voice_library : dict
        The recordings per voice group, from :func:`khazad.voices.library.load_voice_library`.
    """

    voice_library: Dict[str, List[Dict]]

    def pick_voice(self, gender: str, race: str) -> Tuple[str, str]:
        """A random recording from the group that fits, or a narrator voice."""
        for group in (*self._own_groups(gender, race), voice_group(gender, race), "narrator"):
            if self.voice_library.get(group):
                sample = random.choice(self.voice_library[group])
                return f"{group}|{sample['id']}", group
        return "default", "fallback"

    @staticmethod
    def _own_groups(gender: str, race: str) -> Tuple[str, str]:
        """Names of a group that the user can add for exactly this race, such as ``high elf_male`` or ``high_elf_male``."""
        group = f"{race.strip()}_{gender_of(gender) or gender.strip()}".lower()
        return group, group.replace(" ", "_")

    def pick_narrator_voice(self) -> Tuple[str, str]:
        """Returns the configured narrator voice for narration lines.

        Stable by design: the narrator reads all non-spoken text, so a
        single consistent voice is required. The voice is selected by
        filename from config key ``TTSSettings.narrator_voice_file``
        (set via the Voice Lab or config.ini). Falls back to
        ``narrator_1.flac``, then to any available narrator voice.

        Returns
        -------
        tuple[str, str]
            (voice_id, category) for the narrator voice.
        """
        _cfg = ConfigManager()
        wanted = _cfg.get_str(
            "TTSSettings", "narrator_voice_file", fallback="narrator_1.flac"
        )
        return self._pick_named_narrator(wanted)

    def pick_default_voice(self) -> Tuple[str, str]:
        """Returns the fallback voice for unknown NPCs (narrator_1.flac).

        Used when no NPC match is found in the database.
        Falls back to any available narrator voice, or "default" if none exist.

        Returns
        -------
        tuple[str, str]
            (voice_id, category) for the default voice.
        """
        return self._pick_named_narrator("narrator_1.flac")

    def _pick_named_narrator(self, filename: str) -> Tuple[str, str]:
        """Pick a specific narrator voice file, with fallback."""
        if "narrator" not in self.voice_library or not self.voice_library["narrator"]:
            return "default", "fallback"

        for entry in self.voice_library["narrator"]:
            if Path(entry["audio"]).name == filename:
                return f"narrator|{entry['id']}", "narrator"

        # Configured file not found (e.g. user removed a custom voice) —
        # fall back to any narrator voice and warn once per session.
        if not getattr(self, "_narrator_fallback_warned", False):
            log.warning(
                f"Configured narrator voice '{filename}' not found; "
                f"falling back to the first available narrator voice."
            )
            self._narrator_fallback_warned = True
        sample = self.voice_library["narrator"][0]
        return f"narrator|{sample['id']}", "narrator"

    def list_narrator_voices(self) -> List[str]:
        """Return filenames of all available narrator reference voices.

        Used by the Voice Lab to offer the user a choice of stable
        narrator voices (e.g. the Khazad narrator samples).
        """
        if "narrator" not in self.voice_library:
            return []
        return [Path(e["audio"]).name for e in self.voice_library["narrator"]]
