"""Chooses a voice for an NPC, and keeps to that choice."""

from pathlib import Path

from khazad.settings.logs import setup_logger
from khazad.voices.memory import load_npc_memory, save_npc_memory
from khazad.voices.selection import VoiceSelection

log = setup_logger("VOICES")


class VoiceChooser:
    """Gives each NPC a voice that fits its race and gender, and remembers it.

    Attributes
    ----------
    memory : dict
        The remembered voices, by NPC name in lowercase.
    """

    def __init__(self, db, tts_backend, mode: str):
        self.db = db
        self.tts = tts_backend
        self.mode = mode
        self.backend_id = getattr(tts_backend, "backend_id", "omnivoice")
        self.memory = load_npc_memory(mode, self.backend_id)
        self._prune_stale_voices()
        log.info(f"Loaded memory for mode: {mode} | Backend: {self.backend_id}")

    def choose(self, npc_name: str) -> VoiceSelection:
        """
        Determines the appropriate Voice ID for a given NPC.

        Logic:
        1. Check memory cache.
        2. If new, look up Race/Gender in DB.
        3. If unknown, default to 'Narrator'.
        4. Select a random consistent voice based on tags.
        5. Save to memory.

        Parameters
        ----------
        npc_name : str
            The name of the NPC.

        Returns
        -------
        VoiceSelection
            A VoiceSelection object containing voice_id, category, and metadata.
        """
        key = npc_name.lower()
        is_default = False

        if key in self.memory:
            voice_id = self.memory[key]["voice_id"]
            category = self.memory[key].get("category", "")

            # If we are on Kokoro (CPU) but found an OmniVoice ID (contains '|'),
            # force a re-roll.
            if self.backend_id == "kokoro" and "|" in voice_id:
                log.warning(
                    f"Found invalid OmniVoice ID '{voice_id}' for Kokoro backend. "
                    f"Re-assigning voice."
                )
            elif (
                self.backend_id == "omnivoice"
                and "|" not in voice_id
                and voice_id != "default"
            ):
                # If on OmniVoice but found a Kokoro ID (no pipe), allow re-roll.
                pass
            else:
                # Resolve the remembered voice against the current library:
                # the assignment is kept (persisting across sessions), but
                # its id is refreshed when the library changed underneath.
                current_id = self._current_voice_id(self.memory[key])
                if current_id is None:
                    log.info(
                        f"Voice for '{key}' no longer exists - re-assigning"
                    )
                else:
                    if current_id != voice_id:
                        self.memory[key]["voice_id"] = current_id
                        save_npc_memory(self.memory, self.mode)
                    matched_name = self.memory[key].get("name", npc_name)
                    race = self.memory[key].get("race", "")
                    gender = self.memory[key].get("gender", "")
                    return VoiceSelection(
                        voice_id=current_id,
                        category=category,
                        npc_name=matched_name,
                        race=race,
                        gender=gender,
                        is_default=is_default,
                    )

        # New NPC - look up in database
        gender, race, matched_name = self.db.lookup(npc_name)
        if not gender or not race:
            matched_name = "Narrator"
            race, gender = "Narrator", "Narrator"
            is_default = True
            voice_id, category = self.tts.pick_default_voice()
        else:
            voice_id, category = self.tts.pick_voice(gender, race)
        entry = {
            "name": matched_name,
            "race": race,
            "gender": gender,
            "voice_id": voice_id,
            "category": category,
        }
        # Remember the source file so the assignment survives library
        # changes (added/removed voice files shift the index-based ids)
        library = getattr(self.tts, "voice_library", None)
        if library and "|" in voice_id:
            category_, _, idx_str = voice_id.partition("|")
            try:
                sample = library[category_][int(idx_str)]
                entry["voice_file"] = Path(sample["audio"]).name
            except (KeyError, ValueError, IndexError):
                pass
        self.memory[key] = entry
        save_npc_memory(self.memory, self.mode)

        return VoiceSelection(
            voice_id=voice_id,
            category=category,
            npc_name=matched_name,
            race=race,
            gender=gender,
            is_default=is_default,
        )

    def _current_voice_id(self, entry: dict):
        """Resolve a memory entry's voice against the current library.

        Assignments are remembered by source filename when possible, so
        they survive library changes (added/removed voice files shift the
        index-based ids). Returns the valid current voice_id, or None
        when the assigned voice no longer exists - the NPC should then
        get a fresh pick instead of staying silent.
        """
        voice_id = entry.get("voice_id", "")
        library = getattr(self.tts, "voice_library", None)

        # Filename-based resolution: stable across library changes
        if library and entry.get("voice_file"):
            wanted = Path(entry["voice_file"]).name
            for category, voices in library.items():
                for sample in voices:
                    if Path(sample["audio"]).name == wanted:
                        return f"{category}|{sample['id']}"
            return None  # source file is gone - stale

        # Index-based validation for older entries without a voice_file
        if library and "|" in voice_id:
            category, _, idx_str = voice_id.partition("|")
            try:
                idx = int(idx_str)
            except ValueError:
                return None
            voices = library.get(category)
            if voices is None or not (0 <= idx < len(voices)):
                return None
        return voice_id

    def _prune_stale_voices(self) -> None:
        """Remove memory entries whose voice no longer exists in the library.

        Reference voice files come and go (added, removed, renamed), so a
        cached ``voice_id`` can point at a library slot that no longer
        exists - the NPC would then stay silent (generation returns no
        audio). Pruning makes those NPCs get a fresh voice pick on their
        next appearance instead. Entries with a valid voice are kept -
        the memory persists across play sessions.
        """
        library = getattr(self.tts, "voice_library", None)
        if not library:
            return

        stale = [
            key
            for key, entry in self.memory.items()
            if "|" in entry.get("voice_id", "")
            and self._current_voice_id(entry) is None
        ]

        for key in stale:
            log.info(
                f"Voice '{self.memory[key].get('voice_id')}' for "
                f"'{key}' no longer exists - will be re-assigned"
            )
            del self.memory[key]
        if stale:
            save_npc_memory(self.memory, self.mode)
