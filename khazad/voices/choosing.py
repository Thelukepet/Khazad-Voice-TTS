"""Chooses a voice for an NPC, and keeps to that choice."""

from pathlib import Path

from khazad.settings.logs import setup_logger
from khazad.voices.library import is_library_complete
from khazad.voices.memory import load_voice_memory, save_voice_memory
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
        self.memory = load_voice_memory(mode, self.backend_id)
        self._prune_stale_voices()
        log.info(f"Loaded memory for mode: {mode} | Backend: {self.backend_id}")

    def choose(self, npc_name: str) -> VoiceSelection:
        """
        Determines the appropriate Voice ID for a given NPC.

        Logic:
        1. Check memory cache.
        2. If new, look up Race/Gender in DB.
        3. If unknown, use the narrator voice and do not remember it.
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

        if key in self.memory:
            entry = self.memory[key]
            # The voice stays the same, but its id changes when recordings are added or removed
            current_id = self._current_voice_id(entry)
            if current_id is None:
                log.info(f"Voice for '{key}' no longer exists - re-assigning")
            else:
                if current_id != entry["voice_id"]:
                    entry["voice_id"] = current_id
                    self._save()
                return VoiceSelection(
                    voice_id=current_id,
                    category=entry.get("category", ""),
                    npc_name=entry.get("name", npc_name),
                    race=entry.get("race", ""),
                    gender=entry.get("gender", ""),
                )

        # New NPC - look up in database
        gender, race, matched_name = self.db.lookup(npc_name)
        if not gender or not race:
            # Not remembered, so the NPC gets its own voice once the database knows it
            voice_id, category = self.tts.pick_default_voice()
            return VoiceSelection(
                voice_id=voice_id,
                category=category,
                npc_name="Narrator",
                race="Narrator",
                gender="Narrator",
                is_default=True,
            )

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
        self._save()

        return VoiceSelection(
            voice_id=voice_id,
            category=category,
            npc_name=matched_name,
            race=race,
            gender=gender,
        )

    def _save(self) -> None:
        save_voice_memory(self.memory, self.mode, self.backend_id)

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
        if not library or not is_library_complete():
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
            self._save()
