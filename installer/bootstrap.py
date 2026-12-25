"""What the Windows program does before the list of steps can run: it gets uv, Python and Khazad itself.

There is no window code here, so tests can run it. After this, steps.py of the downloaded version does the rest. So an old
Windows program installs a new version in the way that the new version needs.
"""

import contextlib
import hashlib
import http.client
import os
import shutil
import subprocess
import sys
import threading
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, Optional

SOURCE_URL = "https://github.com/Thelukepet/Khazad-Voice-TTS/archive/refs/heads/main.zip"

# A fixed version. Its makers publish this checksum next to the file, with .sha256 behind the name
UV_VERSION = "0.14.0"
UV_URL = f"https://github.com/astral-sh/uv/releases/download/{UV_VERSION}/uv-x86_64-pc-windows-msvc.zip"
UV_SHA256 = "4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f"

# An update keeps these in the install folder. Version 3 kept the player's own voices in data
KEPT = {"venv", "_uv", "data", "__pycache__", ".pytest_cache"}
WORK_FOLDER = "_download"  # Removed afterwards. In it, `old` has what the new version replaces


class InstallError(Exception):
    """Something went wrong. The text is for the player."""


class UpdateError(InstallError):
    """The new files could not be put in place. ``complete`` tells whether all old files are back."""

    def __init__(self, text: str, complete: bool):
        super().__init__(text)
        self.complete = complete


class Cancelled(Exception):
    """The player pressed Cancel."""


class Runner:
    """Runs programs one by one, passes on each line that they print, and can be cancelled from another thread."""

    def __init__(self, log: Callable[[str], None]):
        self.log = log
        self.cancelled = False
        self._program: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()

    def run(self, command: list, cwd: Optional[Path] = None) -> int:
        """Returns the exit code. Raises Cancelled when the player cancelled."""
        command = [str(part) for part in command]
        self.log("$ " + " ".join(command))
        with self._lock:
            self.stop_if_cancelled()
            try:
                self._program = subprocess.Popen(
                    command,
                    cwd=str(cwd) if cwd else None,
                    env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"},
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),  # Only on Windows
                    start_new_session=sys.platform != "win32",
                )
            except OSError as error:
                raise InstallError(f"{command[0]} could not be started: {error}") from error
        for line in self._program.stdout:
            if line.strip():
                self.log(line.rstrip())
        code = self._program.wait()
        self.stop_if_cancelled()
        return code

    def cancel(self) -> None:
        """Also stops the program that is running, with the programs that it started."""
        with self._lock:
            self.cancelled = True
            program = self._program
        if program is None or program.poll() is not None:
            return
        if sys.platform == "win32":
            subprocess.call(
                ["taskkill", "/F", "/T", "/PID", str(program.pid)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        else:
            os.killpg(program.pid, 9)

    def stop_if_cancelled(self) -> None:
        if self.cancelled:
            raise Cancelled


def install(folder: Path, runner: Runner, choice: Optional[int] = None, fresh: bool = False) -> int:
    """Install or update Khazad in this folder. Returns the exit code of steps.py.

    Without a choice for the graphics card, steps.py takes the earlier choice or finds one that fits.
    """
    check_folder(folder)
    folder.mkdir(parents=True, exist_ok=True)
    uv = get_uv(folder, runner)
    if runner.run([uv, "python", "install", "3.12"]) != 0:
        raise InstallError("Python 3.12 could not be installed. Check your internet connection and try again.")
    fetch_source(folder, runner)

    command = [uv, "run", "--no-project", "--python", "3.12", folder / "installer" / "steps.py", "--uv", uv]
    command += ["--no-questions"] if choice is None else ["--graphics", choice]
    return runner.run([*command, *(["--fresh"] if fresh else [])], cwd=folder)


def check_again(folder: Path, runner: Runner) -> int:
    python = folder / "venv" / "Scripts" / "python.exe"
    return runner.run([python, folder / "installer" / "steps.py", "--only-check"], cwd=folder)


def is_installed(folder: Path) -> bool:
    """Whether this is a folder of Khazad, also when an update stopped halfway. Version 3 had its code in src."""
    return sum((folder / name).exists() for name in ("main.py", "khazad", "src", "venv")) >= 2


def check_folder(folder: Path) -> None:
    """Refuse a folder with other files, because the installation replaces folders such as `docs` and `Windows`."""
    if not folder.is_absolute():
        raise InstallError(f"{folder} is not a complete path. Choose a folder such as C:\\Khazad-Voice-TTS")
    if folder.exists() and not folder.is_dir():
        raise InstallError(f"{folder} is a file, not a folder.")
    if folder.exists() and not is_installed(folder):
        # A first installation that stopped early leaves these behind
        others = {path.name for path in folder.iterdir()} - {"_uv", WORK_FOLDER, "venv"}
        if others:
            raise InstallError(f"There are other files in {folder}. Choose an empty or a new folder.")


def get_uv(folder: Path, runner: Runner) -> Path:
    """uv from this computer, from an earlier installation, or downloaded and checked."""
    present = shutil.which("uv")
    if present:
        return Path(present)
    # Not directly in _uv: version 3 put a file there without checking it
    uv = folder / "_uv" / UV_VERSION / "uv.exe"
    if not uv.exists():
        file = uv.with_name("uv.zip")
        file.parent.mkdir(parents=True, exist_ok=True)
        try:
            download(UV_URL, file, runner, sha256=UV_SHA256)
            unpack(file, uv.parent)
        finally:
            file.unlink(missing_ok=True)
    return uv


def fetch_source(folder: Path, runner: Runner) -> None:
    """Download Khazad and put it in the folder. The old version stays when something goes wrong."""
    work = folder / WORK_FOLDER
    missing = put_back(work / "old", folder)  # When the last update was cut off
    if missing:
        raise InstallError(f"{', '.join(missing)} in {work / 'old'} cannot be moved. Close Khazad and try again.")
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    keep = False
    try:
        download(SOURCE_URL, work / "source.zip", runner)
        unpack(work / "source.zip", work / "new")
        # GitHub puts everything in one folder with the name of the branch
        roots = [path.parent for path in (work / "new").glob("*/main.py")]
        if len(roots) != 1:
            raise InstallError("The download does not contain Khazad. Try again later.")
        runner.stop_if_cancelled()
        replace_files(roots[0], folder, work / "old")
    except UpdateError as error:
        keep = not error.complete  # Then it has the only copy of some old files
        raise
    finally:
        if not keep:
            shutil.rmtree(work, ignore_errors=True)


def put_back(old: Path, folder: Path) -> list:
    """Move what is in `old` to the folder. What has a new version there stays in `old`.

    Returns the names that are still missing in the folder.
    """
    for item in list(old.iterdir()) if old.exists() else ():
        if not (folder / item.name).exists():
            with contextlib.suppress(OSError):
                item.rename(folder / item.name)
    return sorted(item.name for item in old.iterdir() if not (folder / item.name).exists()) if old.exists() else []


def replace_files(new: Path, folder: Path, old: Path) -> None:
    """Move the new files to the folder, and what they replace to `old`. When one fails, all old files are put back."""
    old.mkdir()
    added = []
    try:
        for item in sorted(new.iterdir()):
            target = folder / item.name
            if item.name in KEPT:
                continue
            if target.exists():
                target.rename(old / item.name)
            item.rename(target)
            added.append(item.name)
    except OSError as error:
        for name in added:
            with contextlib.suppress(OSError):  # The others must still be put back
                (folder / name).rename(new / name)
        put_back(old, folder)
        left = sorted(path.name for path in old.iterdir())
        result = "Your old version is still there."
        if left:
            result = f"Not everything could be put back ({', '.join(left)}). The next try does that first."
        raise UpdateError(
            f"The files could not be replaced: {error}\nClose Khazad and every window that shows its folder. Then try "
            f"again. {result}",
            complete=not left,
        ) from error


def download(url: str, target: Path, runner: Runner, sha256: str = "") -> None:
    """Download a file. With a checksum, a file that differs is removed and refused."""
    runner.log(f"Downloading {url}")
    try:
        with urllib.request.urlopen(url, timeout=60) as answer, open(target, "wb") as file:
            while block := answer.read(1 << 20):
                runner.stop_if_cancelled()
                file.write(block)
    except (OSError, http.client.HTTPException) as error:
        # Python only knows the certificates that Windows has used before. curl is part of Windows and fetches the others
        runner.log(f"That did not work: {error}. Trying again with curl.")
        curl = shutil.which("curl")
        if not curl or runner.run([curl, "--fail", "--location", "--silent", "--show-error", "-o", target, url]) != 0:
            raise InstallError(
                f"The download failed: {error}\n{url}\nCheck your internet connection. A VPN or a virus scanner can "
                "also stop a download."
            ) from error
    if sha256 and hashlib.sha256(target.read_bytes()).hexdigest() != sha256:
        target.unlink()
        raise InstallError(f"The downloaded file is not the expected one, so it was not used:\n{url}\nTry again.")


def unpack(file: Path, target: Path) -> None:
    try:
        with zipfile.ZipFile(file) as archive:
            archive.extractall(target)
    except zipfile.BadZipFile as error:
        raise InstallError("The download is damaged. Try again.") from error
