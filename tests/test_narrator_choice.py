"""Tests for narrator voice selection."""

import sys
import types
from unittest.mock import MagicMock, patch

# Stub heavy third-party deps so the backend module imports on machines
# without torch/omnivoice installed (e.g. CI runners).
for mod_name in ("torch", "omnivoice"):
    if mod_name not in sys.modules:
        stub = types.ModuleType(mod_name)
        if mod_name == "omnivoice":
            stub.OmniVoice = MagicMock()
        sys.modules[mod_name] = stub

from khazad.speech.omnivoice import OmniVoiceBackend  # noqa: E402


def _backend_with_narrators(filenames):
    """Build an OmniVoiceBackend skeleton with a fake narrator library."""
    backend = OmniVoiceBackend.__new__(OmniVoiceBackend)
    backend.voice_library = {
        "narrator": [
            {"id": i, "text": f"transcript {i}", "audio": f"/ref/narrator/{name}", "type": "wav"}
            for i, name in enumerate(filenames)
        ]
    }
    return backend


class TestNarratorSelection:
    def test_configured_narrator_is_picked(self):
        backend = _backend_with_narrators(
            ["quest_narrator.wav", "narrator_male_01.wav", "narrator_gandalf_01.wav"]
        )
        cfg = MagicMock()
        cfg.get_str.return_value = "narrator_gandalf_01.wav"
        with patch("khazad.voices.cloned_voices.ConfigManager", return_value=cfg):
            voice_id, category = backend.pick_narrator_voice()
        assert voice_id == "narrator|2"
        assert category == "narrator"

    def test_narrator_is_stable_across_calls(self):
        """Same config -> same voice every time (stable narrator)."""
        backend = _backend_with_narrators(
            ["quest_narrator.wav", "narrator_female_01.wav"]
        )
        cfg = MagicMock()
        cfg.get_str.return_value = "narrator_female_01.wav"
        with patch("khazad.voices.cloned_voices.ConfigManager", return_value=cfg):
            first = backend.pick_narrator_voice()
            second = backend.pick_narrator_voice()
            third = backend.pick_narrator_voice()
        assert first == second == third

    def test_fallback_when_configured_file_missing(self):
        backend = _backend_with_narrators(["quest_narrator.wav"])
        cfg = MagicMock()
        cfg.get_str.return_value = "deleted_voice.wav"
        with patch("khazad.voices.cloned_voices.ConfigManager", return_value=cfg):
            voice_id, category = backend.pick_narrator_voice()
        assert voice_id == "narrator|0"
        assert category == "narrator"

    def test_list_narrator_voices(self):
        backend = _backend_with_narrators(["a.wav", "b.wav"])
        assert backend.list_narrator_voices() == ["a.wav", "b.wav"]

    def test_empty_library_returns_default(self):
        backend = OmniVoiceBackend.__new__(OmniVoiceBackend)
        backend.voice_library = {}
        cfg = MagicMock()
        cfg.get_str.return_value = "quest_narrator.wav"
        with patch("khazad.voices.cloned_voices.ConfigManager", return_value=cfg):
            voice_id, category = backend.pick_narrator_voice()
        assert voice_id == "default"
        assert category == "fallback"

