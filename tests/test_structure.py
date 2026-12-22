"""What the folders of the code promise."""

import os
import subprocess
import sys

import pytest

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
    return {
        path: path.stat().st_mtime_ns
        for name in ("data", "templates")
        for path in [PROJECT_ROOT / name, *(PROJECT_ROOT / name).rglob("*")]
    }


@pytest.mark.parametrize("step", ["triggers", "screen", "reading", "quests", "voices", "speech"])
def test_a_step_does_not_know_who_uses_it(step):
    """The steps are used by the narrator and by Voice Lab, never the other way around."""
    for path in (PROJECT_ROOT / "khazad" / step).glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "khazad.app" not in text and "khazad.lab" not in text, path.name
