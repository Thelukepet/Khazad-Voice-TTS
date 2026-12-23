"""Tests for NPC voice memory: persistence, stale-voice pruning, and
filename-based resolution across library changes.

The memory must persist across play sessions - pruning only removes
entries whose assigned voice no longer exists (the NPC would otherwise
stay silent), and assignments are remembered by source filename so they
survive library changes that shift the index-based voice ids.
"""

import types
from unittest.mock import patch

import pytest

from khazad.voices.choosing import VoiceChooser
from khazad.voices.peoples import voice_group


def _make_chooser(library):
    """Bare VoiceChooser with a fake TTS backend and empty memory."""
    chooser = VoiceChooser.__new__(VoiceChooser)
    chooser.mode = "retail"
    chooser.backend_id = "omnivoice"

    class FakeTTS:
        backend_id = "omnivoice"
        voice_library = library

    chooser.tts = FakeTTS()
    chooser.memory = {}
    return chooser


LIBRARY = {
    "dwarf_male": [
        {"id": 0, "audio": "data/ref/dwarf_male_1.flac", "text": "x"},
        {"id": 1, "audio": "data/ref/dwarf_male_breeze2_01.wav", "text": "x"},
        {"id": 2, "audio": "data/ref/dwarf_male_breeze_05.wav", "text": "x"},
    ]
}


class TestPruneStaleVoices:
    def test_valid_entry_survives(self):
        chooser = _make_chooser(LIBRARY)
        chooser.memory = {
            "thorin": {
                "voice_id": "dwarf_male|1",
                "category": "dwarf_male",
                "voice_file": "dwarf_male_breeze2_01.wav",
            }
        }
        with patch("khazad.voices.choosing.save_voice_memory") as save:
            chooser._prune_stale_voices()
        assert "thorin" in chooser.memory
        save.assert_not_called()

    def test_missing_source_file_pruned(self):
        chooser = _make_chooser(LIBRARY)
        chooser.memory = {
            "thorin": {
                "voice_id": "dwarf_male|1",
                "category": "dwarf_male",
                "voice_file": "removed_voice.wav",
            }
        }
        with patch("khazad.voices.choosing.save_voice_memory") as save:
            chooser._prune_stale_voices()
        assert "thorin" not in chooser.memory
        save.assert_called_once()

    def test_stale_index_pruned(self):
        """Old-format entry (no voice_file) with an out-of-range id."""
        chooser = _make_chooser(LIBRARY)
        chooser.memory = {
            "halli": {
                "voice_id": "dwarf_male|15",
                "category": "dwarf_male",
            }
        }
        with patch("khazad.voices.choosing.save_voice_memory"):
            chooser._prune_stale_voices()
        assert "halli" not in chooser.memory

    def test_valid_old_format_kept(self):
        chooser = _make_chooser(LIBRARY)
        chooser.memory = {
            "tindr": {
                "voice_id": "dwarf_male|2",
                "category": "dwarf_male",
            }
        }
        with patch("khazad.voices.choosing.save_voice_memory") as save:
            chooser._prune_stale_voices()
        assert "tindr" in chooser.memory
        save.assert_not_called()

    def test_kokoro_ids_untouched(self):
        """Static backend ids (no pipe) are never pruned."""
        chooser = _make_chooser(LIBRARY)
        chooser.memory = {
            "bard": {"voice_id": "am_echo", "category": "narrator"},
        }
        with patch("khazad.voices.choosing.save_voice_memory") as save:
            chooser._prune_stale_voices()
        assert "bard" in chooser.memory
        save.assert_not_called()

    def test_no_library_noop(self):
        """Kokoro backend has no voice_library - prune must not touch memory."""
        chooser = _make_chooser(None)
        chooser.memory = {
            "bard": {"voice_id": "am_echo", "category": "narrator"},
        }
        with patch("khazad.voices.choosing.save_voice_memory") as save:
            chooser._prune_stale_voices()
        assert "bard" in chooser.memory
        save.assert_not_called()


class TestCurrentVoiceId:
    def test_filename_survives_index_shift(self):
        """Adding a voice shifted the indices - the file is still there."""
        chooser = _make_chooser(LIBRARY)
        entry = {
            "voice_id": "dwarf_male|0",  # stale index
            "voice_file": "dwarf_male_breeze_05.wav",  # now at id 2
        }
        assert chooser._current_voice_id(entry) == "dwarf_male|2"

    def test_filename_missing_returns_none(self):
        chooser = _make_chooser(LIBRARY)
        entry = {
            "voice_id": "dwarf_male|1",
            "voice_file": "gone.wav",
        }
        assert chooser._current_voice_id(entry) is None

    def test_old_format_valid_index(self):
        chooser = _make_chooser(LIBRARY)
        entry = {"voice_id": "dwarf_male|1"}
        assert chooser._current_voice_id(entry) == "dwarf_male|1"

    def test_old_format_invalid_index(self):
        chooser = _make_chooser(LIBRARY)
        entry = {"voice_id": "dwarf_male|99"}
        assert chooser._current_voice_id(entry) is None

    def test_old_format_bad_category(self):
        chooser = _make_chooser(LIBRARY)
        entry = {"voice_id": "unknown_cat|0"}
        assert chooser._current_voice_id(entry) is None

    def test_the_same_file_name_in_another_group(self):
        """The remembered group goes first, wherever it is in the library."""
        voices = [{"id": 0, "audio": "deep.wav"}]
        chooser = _make_chooser({"elf_male": voices, "dwarf_male": voices})
        assert chooser._current_voice_id({"voice_id": "dwarf_male|0", "voice_file": "deep.wav"}) == "dwarf_male|0"
        # Version 3 could put another group in the id, while the chosen group stayed right
        moved = {"voice_id": "elf_male|0", "category": "dwarf_male", "voice_file": "deep.wav"}
        assert chooser._current_voice_id(moved) == "dwarf_male|0"
        assert chooser._current_voice_id({"voice_id": "gone_male|0", "voice_file": "deep.wav"}) == "elf_male|0"


class TestNarratorVoicesAreReplacedOnce:
    @pytest.fixture
    def choose(self, monkeypatch):
        """Chooses for an NPC with a remembered voice. Every pick gives the next recording of the group."""
        saved = []
        monkeypatch.setattr("khazad.voices.choosing.save_voice_memory", lambda memory, *_: saved.append(dict(memory)))
        chooser = _make_chooser({group: [{"id": i, "audio": f"{group}_{i}.wav"} for i in range(9)] for group in ("narrator", "man_male")})
        picks = iter(range(1, 9))

        def pick_voice(gender, race):
            group = voice_group(gender, race) or "narrator"
            return f"{group}|{next(picks)}", group

        chooser.tts.pick_voice = pick_voice
        chooser.tts.pick_default_voice = lambda: ("narrator|0", "narrator")

        def choose(entry, found):
            chooser.db = types.SimpleNamespace(lookup=lambda name: (*found, name))
            if entry:
                chooser.memory["bard"] = entry
            return chooser.choose("Bard").voice_id

        choose.saved = saved
        return choose

    @pytest.mark.parametrize("category, voice", [("narrator", "narrator|3"), ("fallback", "default"), (None, "narrator|3")])
    def test_when_the_race_is_known_now(self, choose, category, voice):
        entry = {"voice_id": voice, "category": category, "race": "Men", "gender": "Male"}
        assert choose(entry, ("Male", "Men")) == "man_male|1"
        assert choose(None, ("Male", "Men")) == "man_male|1"
        assert len(choose.saved) == 1

    @pytest.mark.parametrize("found", [("Male", "Dog"), (None, None)])
    def test_not_when_the_narrator_still_fits(self, choose, found):
        entry = {"voice_id": "narrator|3", "category": "narrator", "race": "Dog", "gender": "Male"}
        assert choose(entry, found) == "narrator|3"
        assert choose.saved == []

    def test_other_voices_stay(self, choose):
        entry = {"voice_id": "man_male|5", "category": "man_male", "race": "Men", "gender": "Male"}
        assert choose(entry, ("Female", "Elf")) == "man_male|5"
        assert choose.saved == []

    def test_no_name_is_the_narrator_and_is_not_remembered(self, choose):
        assert choose(None, (None, None)) == "narrator|0"
        assert choose.saved == []
