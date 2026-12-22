"""Which voice an NPC gets, the voice library, and the choice of engine."""

import sys
import types

import numpy as np
import pytest
import soundfile as sf

from khazad.speech.engines import get_tts_backend
from khazad.settings.folders import ASSETS
from khazad.voices.library import load_all_voices, load_voice_library


@pytest.fixture
def kokoro(monkeypatch):
    """The Kokoro engine without its model. Records what the model is asked to say."""
    said = []

    class KPipeline:
        def __init__(self, lang_code, device):
            pass

        def __call__(self, text, voice, speed, split_pattern):
            said.append((text, voice, speed))
            return [
                ("", "", np.ones(10, dtype=np.float32)),
                ("", "", None),
                ("", "", np.ones(5, dtype=np.float32)),
            ]

    monkeypatch.setitem(sys.modules, "kokoro", types.SimpleNamespace(KPipeline=KPipeline))
    monkeypatch.delitem(sys.modules, "khazad.speech.kokoro", raising=False)
    engine = get_tts_backend("cpu")
    engine.said = said
    yield engine
    sys.modules.pop("khazad.speech.kokoro", None)


class TestKokoro:
    @pytest.mark.parametrize(
        "gender, race, voices",
        [
            ("Male", "Elf", {"am_onyx", "am_puck"}),
            ("Female", "High Elf", {"af_bella", "af_kore", "af_nova"}),
            ("Male", "Dwarf", {"bm_daniel", "am_santa", "am_michael"}),
            ("Female", "Stout-axe", {"af_river", "af_sarah"}),
            ("Male", "River Hobbit", {"bm_fable", "bm_george", "bm_lewis"}),
            ("Female", "Hobbit", {"af_sky", "bf_alice", "bf_emma", "bf_isabella", "bf_lily"}),
            ("Female", "Beorning", {"af_alloy", "af_aoede", "af_heart", "af_jessica"}),
            # A race without its own voices sounds like a human
            ("Female", "Orc", {"af_alloy", "af_aoede", "af_heart", "af_jessica"}),
        ],
    )
    def test_voice_fits_race_and_gender(self, kokoro, gender, race, voices):
        picked = {kokoro.pick_voice(gender, race)[0] for _ in range(200)}
        assert picked == voices

    @pytest.mark.parametrize(
        "gender, race", [("Narrator", "Narrator"), ("Unknown", "Dog"), ("varies", "Elf")]
    )
    def test_the_narrator_voice_is_used_otherwise(self, kokoro, gender, race):
        assert kokoro.pick_voice(gender, race)[0] == "am_echo"
        assert kokoro.pick_default_voice()[0] == "am_echo"
        assert kokoro.pick_narrator_voice()[0] == "am_echo"

    def test_speech_is_joined_and_uses_the_chosen_voice(self, kokoro):
        audio = kokoro.generate("Well met.", "bm_daniel")
        assert kokoro.said == [("Well met.", "bm_daniel", 1.1)]
        assert len(audio) == 15
        assert kokoro.samplerate == 24000


def test_kokoro_takes_over_when_the_gpu_engine_fails(kokoro, monkeypatch):
    # None makes "from omnivoice import OmniVoice" fail, as on a PC without it
    monkeypatch.setitem(sys.modules, "omnivoice", None)
    monkeypatch.delitem(sys.modules, "khazad.speech.omnivoice", raising=False)
    assert get_tts_backend("gpu").backend_id == "kokoro"


class TestLibrary:
    @pytest.fixture
    def folder(self, tmp_path):
        """Three dwarves: two in the shared text file, one with its own text file."""
        dwarves = tmp_path / "Dwarf_Male"
        dwarves.mkdir()
        for name in ("b.flac", "a.flac", "c.wav"):
            (dwarves / name).write_bytes(b"")
        (dwarves / "dwarf_male.txt").write_text('"First text"\n\nSecond text\n')
        (dwarves / "c.txt").write_text('Own\n"text"')
        (tmp_path / "readme.txt").write_text("not a folder")
        return tmp_path

    def test_every_sample_gets_its_text(self, folder):
        library = load_voice_library(folder)

        assert list(library) == ["dwarf_male"]
        found = [
            (v["id"], v["audio"].rsplit(".", 1)[0][-1], v["type"], v["text"].split())
            for v in library["dwarf_male"]
        ]
        assert found == [
            (0, "a", "flac", ["First", "text"]),
            (1, "b", "flac", ["Second", "text"]),
            (2, "c", "wav", ["Own", "text"]),
        ]

    def test_a_sample_without_text_is_left_out(self, folder):
        (folder / "Dwarf_Male" / "d.wav").write_bytes(b"")
        assert len(load_voice_library(folder)["dwarf_male"]) == 3

    def test_no_folder_means_no_voices(self, tmp_path):
        assert load_voice_library(tmp_path / "missing") == {}

    def test_the_shipped_voices(self):
        library = load_voice_library(ASSETS / "voices")
        races = ("dwarf", "elf", "hobbit", "man")
        assert set(library) == {"narrator"} | {
            f"{race}_{gender}" for race in races for gender in ("female", "male")
        }
        assert all(library.values())
        assert "narrator_1.flac" in [
            v["audio"].replace("\\", "/").rsplit("/", 1)[1] for v in library["narrator"]
        ]


class TestOwnVoices:
    @pytest.fixture
    def add(self, user_folder):
        def add(category, name):
            folder = user_folder / "voices" / category
            folder.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(b"")
            (folder / name).with_suffix(".txt").write_text("Mine")

        return add

    def test_they_come_after_the_shipped_ones(self, add):
        shipped = load_all_voices()["elf_male"]
        add("elf_male", "a_first_name.wav")
        add("high_elf_male", "mine.wav")

        library = load_all_voices()

        assert library["elf_male"][:-1] == shipped
        assert (library["elf_male"][-1]["id"], library["elf_male"][-1]["text"]) == (len(shipped), "Mine")
        assert [voice["id"] for voice in library["high_elf_male"]] == [0]

    def test_an_own_voice_replaces_a_shipped_one_with_the_same_name(self, add):
        shipped = load_all_voices()["narrator"]
        add("narrator", "narrator_1.flac")

        voices = load_all_voices()["narrator"]

        assert [voice["id"] for voice in voices] == [voice["id"] for voice in shipped]
        assert [voice["text"] for voice in voices if voice["audio"].endswith("narrator_1.flac")] == ["Mine"]


class TestSaveVoice:
    @pytest.fixture
    def library(self, monkeypatch):
        from khazad.lab import library

        monkeypatch.setattr(library, "VOICE_LIBRARY", {})
        return library

    def test_a_saved_voice_is_in_the_library(self, library, tmp_path):
        recording = tmp_path / "recording.flac"
        sf.write(recording, np.zeros(25 * 8000), 8000)

        message = library.save_voice(str(recording), "elf_male", "My Elf! 1", "Well met")

        assert message == "Saved to elf_male/my_elf_1"
        assert "my_elf_1.wav" in library.get_samples_for_category("elf_male")
        path, text = library.load_library_sample("elf_male", "my_elf_1.wav")
        assert text == "Well met"
        assert sf.info(path).duration == 20

    def test_a_voice_needs_a_recording_a_group_a_name_and_a_text(self, library, user_folder):
        assert library.save_voice("", "elf_male", "name", "text") == "Missing info."
        assert library.save_voice("a.wav", "elf_male", "", "text") == "Missing info."
        assert library.save_voice("a.wav", None, "name", "text") == "Missing info."
        assert library.save_voice("a.wav", "elf_male", "name", " ").startswith("Missing transcript")
        assert not (user_folder / "voices").exists()
