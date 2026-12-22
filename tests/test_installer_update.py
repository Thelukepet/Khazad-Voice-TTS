"""What the Update button of the Windows installer keeps and replaces."""

import importlib.util
import zipfile

import pytest

from tests.driver import PROJECT_ROOT

pytest.importorskip("tkinter")

NEW_VERSION = {
    "main.py": "new",
    "khazad/app/narrator.py": "new",
    "khazad/assets/templates/start_leaf.png": "new",
    "khazad/assets/database/npc_data.db": "new",
    "khazad/assets/voices/elf_male/new_elf.wav": "new",
    "docs/guide.md": "new",
}
INSTALLED = {
    "main.py": "old",
    "khazad/app/narrator.py": "old",
    "khazad/removed_module.py": "old",
    "src/engine.py": "3.x",
    "templates/start_leaf.png": "old",
    "templates/user_start.png": "calibration",
    "data/npc_data.db": "old",
    "data/npc_manual.csv": "own corrections",
    "data/reference_audio/elf_male/my_voice.wav": "own voice",
    "venv/Scripts/python.exe": "python",
    "_uv/uv.exe": "uv",
    "my_notes.txt": "own file",
}


@pytest.fixture
def updated(monkeypatch, tmp_path):
    """Install folder after the update. Returns a function that reads a file in it, or None."""
    spec = importlib.util.spec_from_file_location(
        "installer_setup", PROJECT_ROOT / "installer" / "setup.py"
    )
    setup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(setup)

    def download(self, url, destination, label=""):
        with zipfile.ZipFile(destination, "w") as z:
            for name, content in NEW_VERSION.items():
                z.writestr(f"Khazad-Voice-TTS-main/{name}", content)

    monkeypatch.setattr(setup.InstallerApp, "_download", download)
    monkeypatch.setattr(setup.InstallerApp, "_log", lambda *args: None)

    folder = tmp_path / "Khazad-Voice-TTS"
    for name, content in INSTALLED.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(content)

    # The update step can only be reached inside the window class, and a window needs a desktop
    installer = setup.InstallerApp.__new__(setup.InstallerApp)
    installer._download_project(folder)

    def read(name):
        return (folder / name).read_text() if (folder / name).exists() else None

    read.folder = folder
    return read


def test_the_program_is_replaced(updated):
    assert updated("main.py") == "new"
    assert updated("khazad/app/narrator.py") == "new"
    assert updated("khazad/removed_module.py") is None
    assert updated("docs/guide.md") == "new"


def test_the_code_of_version_3_stays_unused(updated):
    """The released installer never removes a folder that is gone from the new version."""
    assert updated("src/engine.py") == "3.x"


def test_own_voices_corrections_and_python_are_kept(updated):
    assert updated("data/reference_audio/elf_male/my_voice.wav") == "own voice"
    assert updated("data/npc_manual.csv") == "own corrections"
    assert updated("venv/Scripts/python.exe") == "python"
    assert updated("_uv/uv.exe") == "uv"
    assert updated("my_notes.txt") == "own file"


def test_nothing_temporary_is_left(updated):
    names = {path.name for path in updated.folder.iterdir()}
    assert names == {"main.py", "khazad", "src", "templates", "data", "docs", "venv", "_uv", "my_notes.txt"}


def test_calibration_is_kept(updated):
    """D1: only a folder that the new version also has is replaced, and templates/ is gone from it."""
    assert updated("templates/user_start.png") == "calibration"


def test_new_voices_and_database_arrive(updated):
    """D2: they are in khazad/ now. The folder data/ is never updated."""
    assert updated("khazad/assets/templates/start_leaf.png") == "new"
    assert updated("khazad/assets/voices/elf_male/new_elf.wav") == "new"
    assert updated("khazad/assets/database/npc_data.db") == "new"
