"""
Shared fixtures, and the walls around the tests.

The program keeps settings, calibration and voice memory in ``~/.khazad-voice-tts``. Where
that is, is decided when the program is imported. So the home folder is replaced here, before any import of ``khazad``.
"""

import os
import shutil
import tempfile
from pathlib import Path
from unittest.mock import Mock

import pytest

REAL_HOME = Path.home()
TEST_HOME = Path(tempfile.mkdtemp(prefix="khazad-tests-"))
os.environ["HOME"] = os.environ["USERPROFILE"] = str(TEST_HOME)
# Tesseract gets up to 50 times slower when its threads compete with other work on the machine
os.environ.setdefault("OMP_THREAD_LIMIT", "1")
# Sentence data that is already on this machine may be read, so it is not downloaded every run
os.environ["NLTK_DATA"] = os.pathsep.join(
    filter(None, [os.environ.get("NLTK_DATA"), str(REAL_HOME / "nltk_data")])
)

import nltk  # noqa: E402  Before any test replaces torch, which nltk loads when it is there

from tests import audio  # noqa: E402

audio.install()  # Before test modules import khazad.speech.playback

from tests import driver  # noqa: E402

driver.install_fake_input()


def _real_user_files() -> dict:
    """Size and time of every file in the real user folder, except the large downloaded models."""
    folder = REAL_HOME / ".khazad-voice-tts"
    return {
        path: (path.stat().st_size, path.stat().st_mtime_ns)
        for path in folder.rglob("*")
        if path.is_file() and folder / "models" not in path.parents
    }


_files_before = _real_user_files()


def pytest_sessionfinish(session):
    changed = {p for p, _ in _files_before.items() ^ _real_user_files().items()}
    if changed:
        print(f"\nThe real user folder changed during the tests: {sorted(map(str, changed))}")
        print("Either a test did this, or the program was running at the same time.")
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_unconfigure(config):
    shutil.rmtree(TEST_HOME, ignore_errors=True)


@pytest.fixture(scope="session", autouse=True)
def _sentence_data(request):
    """Have the NLTK sentence data ready, and keep the program from downloading it again."""
    try:
        nltk.data.find("tokenizers/punkt_tab")
    except LookupError:
        folder = str(request.config.cache.mkdir("nltk_data"))
        nltk.data.path.append(folder)
        nltk.download("punkt_tab", download_dir=folder, quiet=True)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(nltk, "download", lambda *args, **kwargs: True)
        yield


@pytest.fixture(autouse=True)
def user_folder():
    """An empty user folder with default settings for every test."""
    from khazad.settings.config import ConfigManager

    folder = ConfigManager.USER_DATA_DIR
    assert TEST_HOME in folder.parents, f"Tests would write in {folder}"
    shutil.rmtree(folder, ignore_errors=True)
    restart_settings()
    return folder


def restart_settings():
    """Read the settings from disk again, as a new start of the program does."""
    from khazad.settings.config import ConfigManager

    settings = ConfigManager()
    settings.__init__()
    return settings


@pytest.fixture
def restart():
    return restart_settings


@pytest.fixture(scope="session")
def database():
    """The shipped NPC and quest database. Loading it takes a second, so it is shared."""
    from khazad.quests.database import NPCDatabaseSQLite

    return NPCDatabaseSQLite()


@pytest.fixture
def app(monkeypatch, tmp_path, database):
    """The program with a named character and an empty Script.log. Start it with ``app.start()``."""
    script_log = tmp_path / "Script.log"
    script_log.write_text("")
    settings = restart_settings()
    settings.config.set("PlayerIdentity", "character_name", "Luthred")
    settings.config.set("DefaultRetailMode", "plugin_script_log_path", str(script_log))
    running = driver.App(monkeypatch, database, script_log)
    yield running
    running.close()


@pytest.fixture
def reader(monkeypatch):
    """Reads given sentences aloud. Finding the window and OCR are skipped; ``app`` covers those."""
    return Reader(monkeypatch)


class Reader:
    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.clock = driver.Clock()
        self.voice = driver.FakeVoice()
        self.speaker = driver.FakeSpeaker(monkeypatch, self.voice)
        self.engine = None
        monkeypatch.setattr("khazad.speech.speaker.time", self.clock)
        self.npcs = Mock()
        self.npcs.lookup.side_effect = lambda name: (
            ("Male", "Dwarf", name) if name == "Gimli" else (None, None, name)
        )

    def read(self, *sentences: str, npc: str = "Gimli", voice_mix: bool = False) -> None:
        """Speak the sentences. Returns when the speech has ended."""
        from khazad.app.narrator import NarratorEngine
        from khazad.reading.reader import Crops, Reading

        if self.engine is None:
            self.engine = NarratorEngine(
                self.npcs, self.voice, mode="retail", voice_mix=voice_mix
            )
        text = " ".join(sentences)
        reading = Reading(crops=Crops(text="found"), ocr_text=text, text=text, npc_name=npc)
        self.monkeypatch.setattr(self.engine.reader, "read", lambda image, npc_name, search: reading)
        self.engine.read_aloud(None, npc)
