"""Reading and writing the user's files, so that a crash or a broken file never costs them their data."""

import json
import locale
import os
import tempfile
import time
from pathlib import Path

from khazad.settings.logs import setup_logger

log = setup_logger("FILES")


def save_file(path: Path, content: str | bytes) -> None:
    """Replace the whole file, or leave it as it was when something goes wrong.

    The content goes to a temporary file in the same folder first. That file then takes the place of the old one.
    """
    path = Path(os.path.realpath(path))  # A link stays a link
    path.parent.mkdir(parents=True, exist_ok=True)
    data = content.encode("utf-8") if isinstance(content, str) else content
    handle, temporary = tempfile.mkstemp(prefix=f"{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        _swap(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def _swap(source: str | Path, path: Path) -> None:
    """On Windows this fails while another program, such as a virus scanner, has the file open. So try for a second."""
    for _ in range(20):
        try:
            return os.replace(source, path)
        except PermissionError:
            time.sleep(0.05)
    os.replace(source, path)


def save_json(path: Path, content: dict) -> None:
    save_file(path, json.dumps(content, indent=4))


def read_text(path: Path) -> str:
    """The text of a file. Versions before 2.0 did not write UTF-8 on Windows, so that is read too."""
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode(locale.getpreferredencoding(False))


def read_json(path: Path) -> dict | None:
    """The content of a JSON file, or None when there is no file or it is broken. A broken file is set aside."""
    if not path.exists():
        return None
    try:
        content = json.loads(read_text(path))
        if not isinstance(content, dict):
            raise ValueError("it does not hold names and values")
        return content
    except ValueError as error:  # Also covers broken JSON and unreadable characters
        set_aside(path, error)
        return None


def set_aside(path: Path, error: Exception) -> None:
    """Rename a broken file, so that it is not overwritten, and tell the user."""
    number = 1
    while (copy := path.with_name(f"{path.name}.broken-{number}")).exists():
        number += 1
    try:
        _swap(path, copy)
    except OSError:  # Another program has the file open. A copy also saves the content
        save_file(copy, path.read_bytes())
    log.warning(f"{path.name} is broken and is not used. It is kept as {copy}. Reason: {error}")
