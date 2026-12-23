"""Chooses a voice for an NPC, and keeps to that choice."""

from pathlib import Path
from typing import Optional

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

    def choose(self, npc_name: Optional[str]) -> VoiceSelection:
        """The voice for an NPC: the remembered one, else a random one that fits its race and gender.

        Without a name, or when the database does not know the NPC, it is the narrator voice. That is not remembered,
        so the NPC gets its own voice once the database knows it.
        """
        if not npc_name:
            return self._narrator()

        key = npc_name.lower()
        remembered = self._remembered(key, npc_name)
        if remembered and not _is_narrator(remembered.category):
            return remembered

        gender, race, matched_name = self.db.lookup(npc_name)
        if not gender or not race:
            return remembered or self._narrator()

        voice_id, category = self.tts.pick_voice(gender, race)
        if remembered and _is_narrator(category):
            return remembered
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

    def _narrator(self) -> VoiceSelection:
        voice_id, category = self.tts.pick_default_voice()
        return VoiceSelection(
            voice_id=voice_id,
            category=category,
            npc_name="Narrator",
            race="Narrator",
            gender="Narrator",
            is_default=True,
        )

    def _remembered(self, key: str, npc_name: str) -> Optional[VoiceSelection]:
        """The remembered voice. None when there is none, or when it no longer exists."""
        entry = self.memory.get(key)
        if entry is None:
            return None
        # The voice stays the same, but its id changes when recordings are added or removed
        current_id = self._current_voice_id(entry)
        if current_id is None:
            log.info(f"Voice for '{key}' no longer exists - re-assigning")
            return None
        if current_id != entry["voice_id"]:
            entry["voice_id"] = current_id
            self._save()
        return VoiceSelection(
            voice_id=current_id,
            category=entry.get("category") or current_id.partition("|")[0],
            npc_name=entry.get("name", npc_name),
            race=entry.get("race", ""),
            gender=entry.get("gender", ""),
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
            # Two groups can have a file with the same name. The group that was chosen goes first. Version 3 did not
            # look at it and could put another group in the id
            chosen = entry.get("category") or voice_id.partition("|")[0]
            for group in sorted(library, key=lambda group: group != chosen):
                for sample in library[group]:
                    if Path(sample["audio"]).name == wanted:
                        return f"{group}|{sample['id']}"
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


def _is_narrator(group: str) -> bool:
    """The NPC has no voice of its own: "fallback" was used when there was no voice for it."""
    return group in ("narrator", "fallback", "default")
