"""What the folders of the code promise."""

import io
import os
import re
import sqlite3
import subprocess
import sys
import tarfile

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


@pytest.fixture(scope="module")
def download():
    """The names of the files that a player downloads. GitHub makes the zip in the same way."""
    if not (PROJECT_ROOT / ".git").exists():
        pytest.skip("needs git")
    archive = subprocess.run(
        ["git", "archive", "--worktree-attributes", "HEAD"], cwd=PROJECT_ROOT, capture_output=True, check=True
    )
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as files:
        return {member.name for member in files if member.isfile()}


def test_the_download_has_nothing_that_only_developers_need(download):
    unwanted = ("experiments/", "tests/", "eval/", "docs/2.0/", "docs/review/", "docs/agents/", ".github/")
    assert [name for name in download if name.startswith(unwanted) or name.endswith(".ipynb")] == []


def test_the_download_has_everything_that_the_program_needs(download):
    needed = ["khazad", "installer", "Linux", "Windows", "main.py", "pyproject.toml", "logo.ico", "LICENSE", "README.md"]
    shipped = subprocess.run(
        ["git", "ls-tree", "-r", "-z", "--name-only", "HEAD", *needed], cwd=PROJECT_ROOT, capture_output=True, check=True
    )
    assert set(shipped.stdout.decode().rstrip("\0").split("\0")) - download == set()


def test_links_in_the_readme_work_in_the_download(download):
    text = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    links = re.findall(r'\]\(([^)#:]+)\)|src="([^":]+)"', text)
    assert links
    for link in {a or b for a, b in links}:
        assert link in download, link


def test_every_shipped_template_is_used():
    source = "".join(path.read_text(encoding="utf-8") for path in (PROJECT_ROOT / "khazad" / "screen").glob("*.py"))
    for file in (ASSETS / "templates").iterdir():
        assert file.name in source, file.name


def test_git_ignores_no_shipped_file():
    """Such a file works for the developer, but is silently missing for everyone else."""
    result = subprocess.run(
        ["git", "ls-files", "--others", "--ignored", "--exclude-standard", "khazad"],
        cwd=PROJECT_ROOT, capture_output=True, text=True,
    )
    assert [name for name in result.stdout.splitlines() if "__pycache__" not in name] == []


def test_the_guide_names_every_folder():
    text = (PROJECT_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    for folder in (PROJECT_ROOT / "khazad").iterdir():
        if folder.is_dir() and folder.name != "__pycache__":
            assert f"`khazad/{folder.name}/`" in text, folder.name
    for name in re.findall(r"`((?:khazad|tests|installer|eval|docs|experiments|Linux|Windows)/[\w./-]*)`", text):
        assert (PROJECT_ROOT / name).exists(), name
