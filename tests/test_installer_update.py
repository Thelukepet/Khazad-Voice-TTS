"""What the Windows program does before steps.py: get uv and Khazad, and replace the old version."""

import hashlib
import os
import sys
import threading
import zipfile
from pathlib import Path

import pytest

from tests.driver import PROJECT_ROOT, load_installer_module

bootstrap = load_installer_module("bootstrap")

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
def runner():
    return bootstrap.Runner(lambda line: None)


def _zip(path, files, root="Khazad-Voice-TTS-main/"):
    with zipfile.ZipFile(path, "w") as z:
        for name, content in files.items():
            z.writestr(root + name, content)


@pytest.fixture
def folder(tmp_path):
    """An installed older version."""
    folder = tmp_path / "Khazad-Voice-TTS"
    for name, content in INSTALLED.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(content)
    return folder


@pytest.fixture
def source(tmp_path, monkeypatch):
    """The file that is downloaded."""
    file = tmp_path / "source.zip"
    _zip(file, NEW_VERSION)
    monkeypatch.setattr(bootstrap, "SOURCE_URL", file.as_uri())
    return file


def _files(folder):
    return {p.relative_to(folder).as_posix(): p.read_text() for p in folder.rglob("*") if p.is_file()}


@pytest.fixture
def updated(folder, source, runner):
    """Returns a function that reads a file in the install folder after the update, or None."""
    bootstrap.fetch_source(folder, runner)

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
    """An update never removes a folder that is gone from the new version."""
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


@pytest.mark.parametrize("content", [b"", b"half a file", None])
def test_a_wrong_download_leaves_the_old_version(folder, source, runner, content):
    if content is None:
        _zip(source, {"readme.txt": "something else"})
    else:
        source.write_bytes(content)

    with pytest.raises(bootstrap.InstallError):
        bootstrap.fetch_source(folder, runner)

    assert _files(folder) == INSTALLED


def test_a_file_that_is_in_use_puts_the_old_version_back(folder, source, runner, monkeypatch):
    rename = Path.rename

    def locked(self, target):
        if self == folder / "main.py":
            raise PermissionError("in use")
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", locked)

    with pytest.raises(bootstrap.InstallError, match="Your old version is still there"):
        bootstrap.fetch_source(folder, runner)

    assert _files(folder) == INSTALLED


def test_what_cannot_be_put_back_is_put_back_by_the_next_try(folder, source, runner, monkeypatch):
    """A virus scanner holds a new file just when the old version is put back."""
    rename = Path.rename

    def locked(self, target):
        if self == folder / "main.py" or (self == folder / "khazad" and "new" in Path(target).parts):
            raise PermissionError("in use")
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", locked)
    with pytest.raises(bootstrap.InstallError, match=r"could be put back \(khazad\)"):
        bootstrap.fetch_source(folder, runner)
    assert (folder / bootstrap.WORK_FOLDER / "old" / "khazad" / "removed_module.py").read_text() == "old"

    monkeypatch.undo()
    monkeypatch.setattr(bootstrap, "SOURCE_URL", source.as_uri())
    bootstrap.fetch_source(folder, runner)

    assert (folder / "khazad" / "app" / "narrator.py").read_text() == "new"
    assert not (folder / bootstrap.WORK_FOLDER).exists()


def test_an_update_that_was_cut_off_is_undone_by_the_next_try(folder, source, runner):
    old = folder / bootstrap.WORK_FOLDER / "old"
    old.mkdir(parents=True)
    (folder / "main.py").rename(old / "main.py")
    source.write_bytes(b"no internet")

    bootstrap.check_folder(folder)
    with pytest.raises(bootstrap.InstallError):
        bootstrap.fetch_source(folder, runner)

    assert _files(folder) == INSTALLED


def test_a_folder_with_other_files_is_refused(tmp_path, folder):
    bootstrap.check_folder(folder)
    bootstrap.check_folder(tmp_path / "new folder")
    (tmp_path / "stopped early" / "_uv").mkdir(parents=True)
    bootstrap.check_folder(tmp_path / "stopped early")

    (tmp_path / "Documents" / "Windows").mkdir(parents=True)
    with pytest.raises(bootstrap.InstallError, match="other files"):
        bootstrap.check_folder(tmp_path / "Documents")
    with pytest.raises(bootstrap.InstallError, match="complete path"):
        bootstrap.check_folder(Path("Khazad"))


# --- Downloads ---


@pytest.fixture
def no_uv(monkeypatch):
    which = bootstrap.shutil.which
    monkeypatch.setattr(bootstrap.shutil, "which", lambda name: None if name == "uv" else which(name))


def test_uv_is_used_when_its_checksum_is_right(tmp_path, runner, no_uv, monkeypatch):
    _zip(tmp_path / "uv.zip", {"uv.exe": "program"}, root="")
    monkeypatch.setattr(bootstrap, "UV_URL", (tmp_path / "uv.zip").as_uri())
    monkeypatch.setattr(bootstrap, "UV_SHA256", hashlib.sha256((tmp_path / "uv.zip").read_bytes()).hexdigest())

    uv = bootstrap.get_uv(tmp_path, runner)

    assert uv.read_text() == "program"
    assert [path.name for path in uv.parent.iterdir()] == ["uv.exe"]


def test_the_unchecked_uv_of_version_3_is_not_used(folder, runner, no_uv, monkeypatch):
    monkeypatch.setattr(bootstrap, "UV_URL", (folder / "nothing.zip").as_uri())
    monkeypatch.setattr(bootstrap.shutil, "which", lambda name: None)

    with pytest.raises(bootstrap.InstallError, match="download failed"):
        bootstrap.get_uv(folder, runner)


def test_uv_with_another_checksum_is_refused(tmp_path, runner, no_uv, monkeypatch):
    _zip(tmp_path / "uv.zip", {"uv.exe": "something else"}, root="")
    monkeypatch.setattr(bootstrap, "UV_URL", (tmp_path / "uv.zip").as_uri())

    with pytest.raises(bootstrap.InstallError, match="not the expected one"):
        bootstrap.get_uv(tmp_path, runner)

    assert not [path for path in (tmp_path / "_uv").rglob("*") if path.is_file()]


def test_curl_is_tried_when_python_cannot_download(tmp_path, runner, monkeypatch):
    """Python fails when Windows does not have the certificate yet (issue 37)."""

    def no_certificate(url, timeout):
        raise OSError("CERTIFICATE_VERIFY_FAILED")

    commands = []
    monkeypatch.setattr(bootstrap.urllib.request, "urlopen", no_certificate)
    monkeypatch.setattr(bootstrap.shutil, "which", lambda name: "curl")
    monkeypatch.setattr(runner, "run", lambda command, cwd=None: commands.append(command) or len(commands) - 1)

    bootstrap.download("https://example.org/file", tmp_path / "file", runner)
    assert commands[0][0] == "curl" and commands[0][-1] == "https://example.org/file"

    with pytest.raises(bootstrap.InstallError, match="CERTIFICATE_VERIFY_FAILED"):
        bootstrap.download("https://example.org/file", tmp_path / "file", runner)


# --- From the window to steps.py ---


@pytest.fixture
def imitated(runner, monkeypatch, source):
    """Commands are remembered, and only `python install` can fail."""
    commands = []
    monkeypatch.setattr(bootstrap, "get_uv", lambda folder, runner: Path("uv"))
    runner.python_result = 0

    def run(command, cwd=None):
        commands.append([str(part) for part in command])
        return runner.python_result if "install" in command else 3

    monkeypatch.setattr(runner, "run", run)
    return commands


def test_a_new_installation_runs_the_downloaded_steps(tmp_path, runner, imitated):
    folder = tmp_path / "new" / "Khazad"

    assert bootstrap.install(folder, runner, choice=2, fresh=True) == 3

    assert imitated[-1][-5:] == ["--uv", "uv", "--graphics", "2", "--fresh"]
    assert str(folder / "installer" / "steps.py") in imitated[-1]
    assert (folder / "main.py").read_text() == "new"


def test_an_update_asks_nothing_and_keeps_the_environment(folder, runner, imitated):
    bootstrap.install(folder, runner)

    assert "--no-questions" in imitated[-1] and "--fresh" not in imitated[-1]


def test_without_python_nothing_is_replaced(folder, runner, imitated):
    runner.python_result = 1

    with pytest.raises(bootstrap.InstallError, match="Python 3.12"):
        bootstrap.install(folder, runner)

    assert _files(folder) == INSTALLED


def test_the_output_of_a_program_is_passed_on():
    lines = []
    code = bootstrap.Runner(lines.append).run([sys.executable, "-c", "print('caf\\u00e9\\n\\nend'); raise SystemExit(4)"])

    assert code == 4
    assert lines[-2:] == ["café", "end"]


def test_a_program_that_does_not_exist_gives_a_message():
    with pytest.raises(bootstrap.InstallError, match="no-such-program"):
        bootstrap.Runner(lambda line: None).run(["no-such-program"])


@pytest.mark.skipif(not hasattr(os, "killpg"), reason="looks at processes in the way of Linux")
def test_cancel_stops_the_program_and_what_it_started(tmp_path):
    """Pressing Cancel during a download of gigabytes must not wait for the end of it."""
    child = "import subprocess, sys; p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); " \
            "print('child', p.pid, flush=True); p.wait()"
    started, pid = threading.Event(), []

    def log(line):
        if line.startswith("child"):
            pid.append(int(line.split()[1]))
            started.set()

    runner = bootstrap.Runner(log)
    threading.Thread(target=lambda: started.wait(20) and runner.cancel(), daemon=True).start()

    with pytest.raises(bootstrap.Cancelled):
        runner.run([sys.executable, "-c", child])  # Ends when nothing holds the output any more

    state = Path(f"/proc/{pid[0]}/stat")
    assert not state.exists() or state.read_text().split()[2] == "Z"
    with pytest.raises(bootstrap.Cancelled):
        runner.run([sys.executable, "-c", "pass"])


# --- The windows ---


def test_no_private_address_or_token_is_left():
    for file in (PROJECT_ROOT / "installer").glob("*.py"):
        text = file.read_text(encoding="utf-8").lower()
        assert "gitea" not in text and "token" not in text and "192.168" not in text, file.name


@pytest.fixture
def window(monkeypatch):
    """The Windows program with an imitation of tkinter. Its background work runs at once."""
    pytest.importorskip("tkinter")
    from unittest.mock import MagicMock

    setup = load_installer_module("setup")
    monkeypatch.setattr(setup, "tk", MagicMock())
    monkeypatch.setattr(setup, "ttk", MagicMock())
    monkeypatch.setattr(setup.graphics, "find_card", lambda: None)
    root = MagicMock()
    root.winfo_screenwidth.return_value = root.winfo_screenheight.return_value = 1000
    root.after = lambda wait, action: action()

    class AtOnce:
        def __init__(self, target, args=(), daemon=None):
            self.start = lambda: target(*args)

    monkeypatch.setattr(setup.threading, "Thread", AtOnce)
    program = setup.InstallerApp(root)
    program.install_dir.get.return_value = "/new/Khazad"
    program.step_label = MagicMock()
    program.setup = setup
    return program


def _title(program):
    return program.step_label.config.call_args.kwargs["text"]


@pytest.mark.parametrize(
    "result, title",
    [(0, "Complete!"), (3, "Installed, But Not Ready Yet"), (1, "Installation Failed")],
)
def test_the_last_window_says_what_steps_found(window, monkeypatch, result, title):
    monkeypatch.setattr(window.setup.bootstrap, "install", lambda *args, **options: result)

    window._start_update()

    assert _title(window) == title


@pytest.mark.parametrize("error", [bootstrap.InstallError("The download failed"), bootstrap.Cancelled(), ValueError("?")])
def test_every_error_reaches_the_last_window(window, monkeypatch, error):
    def fail(*args, **options):
        raise error

    monkeypatch.setattr(window.setup.bootstrap, "install", fail)

    window._start_install()

    assert _title(window) == "Installation Failed"


def test_a_check_that_is_cancelled_can_be_done_again(window, monkeypatch):
    def cancelled(*args):
        raise bootstrap.Cancelled

    monkeypatch.setattr(window.setup.bootstrap, "check_again", cancelled)

    window._start_check()

    assert _title(window) == "Installed, But Not Ready Yet"


def test_closing_the_window_stops_the_installation(window):
    window._close()

    assert window._runner.cancelled
    window.root.destroy.assert_called_once()


def test_a_wrong_folder_is_refused_before_the_next_window(window, tmp_path):
    (tmp_path / "photo.png").touch()
    window.install_dir.get.return_value = str(tmp_path)
    window._show_location()

    window._on_next()

    assert "other files" in window.location_problem.config.call_args.kwargs["text"]
    assert window.current_step == 1


def test_the_log_shows_the_step(window):
    window._show_progress("Installing...", lambda runner: runner.log("[3/7] Summoning the Voice") or 0)

    assert window._output == ["[3/7] Summoning the Voice"]
    window.status_label.config.assert_any_call(text="Step 3 of 7: Summoning the Voice")
