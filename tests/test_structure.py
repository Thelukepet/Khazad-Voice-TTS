"""What the folders of the code promise."""

import os
import sqlite3
import subprocess
import sys

import pytest

from khazad.screen.templates import user_template_files
from khazad.settings.folders import ASSETS
from tests.driver import PROJECT_ROOT

MODULES = sorted(
    ".".join(path.relative_to(PROJECT_ROOT).with_suffix("").parts)
    for path in (PROJECT_ROOT / "khazad").rglob("*.py")
    if path.name != "__init__.py"
)

IMPORT_ALL = """
import importlib, sys, types
from unittest.mock import MagicMock
import nltk  # Before torch is replaced, because nltk looks at it

# Needs a desktop, a graphics card or a large download
for name in ("pynput", "kokoro", "omnivoice", "torch"):
    sys.modules[name] = MagicMock()
for name in sys.argv[1:]:
    importlib.import_module(name)
"""


def test_importing_the_program_writes_nothing(tmp_path):
    home, folder = tmp_path / "home", tmp_path / "folder"
    home.mkdir()
    folder.mkdir()
    env = {
        **os.environ,
        "HOME": str(home),
        "USERPROFILE": str(home),
        "PYTHONPATH": str(PROJECT_ROOT),
        "PYTHONDONTWRITEBYTECODE": "1",
        "MPLCONFIGDIR": str(tmp_path / "matplotlib"),  # Gradio's, not ours
    }
    before = _shipped_files()

    result = subprocess.run(
        [sys.executable, "-c", IMPORT_ALL, "main", *MODULES],
        cwd=folder, env=env, capture_output=True, text=True,
    )

    assert result.returncode == 0, result.stderr
    assert not (home / ".khazad-voice-tts").exists()
    assert list(folder.iterdir()) == []
    assert _shipped_files() == before


def _shipped_files():
    return {path: path.stat().st_mtime_ns for path in [ASSETS, *ASSETS.rglob("*")]}


def test_every_shipped_folder_ends_up_in_the_built_package():
    """Setuptools silently leaves out folders whose name cannot be a package, such as "high elf"."""
    folders = [path for path in ASSETS.rglob("*") if path.is_dir()]
    assert folders
    assert [path.name for path in folders if not path.name.isidentifier()] == []


def test_the_shipped_files_are_not_where_old_installers_keep_user_files():
    """The 3.x installer replaces templates/ and never updates data/, so 2.0 cannot ship those folders."""
    shipped = subprocess.run(["git", "ls-files", "templates", "data"], cwd=PROJECT_ROOT, capture_output=True, text=True)
    assert shipped.stdout == ""


def test_a_missing_shipped_database_is_not_made_in_the_package(monkeypatch, tmp_path):
    from khazad.quests import building

    monkeypatch.setattr(building, "ASSETS", tmp_path)
    with pytest.raises(FileNotFoundError, match="Install the program again"):
        building.open_database(str(tmp_path / "npc_data.csv"), tmp_path / "quests.xml", tmp_path / "labels.xml")
    assert list(tmp_path.iterdir()) == []


def test_shipped_files_are_never_changed(database, user_folder):
    before = _shipped_files()
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        database.conn.execute("DELETE FROM npcs")
    for mode in ("retail", "echoes"):
        assert all(user_folder in path.parents for path in user_template_files(mode).values())
    assert _shipped_files() == before


@pytest.mark.parametrize("step", ["triggers", "screen", "reading", "quests", "voices", "speech"])
def test_a_step_does_not_know_who_uses_it(step):
    """The steps are used by the narrator and by Voice Lab, never the other way around."""
    for path in (PROJECT_ROOT / "khazad" / step).glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "khazad.app" not in text and "khazad.lab" not in text, path.name
