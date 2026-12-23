"""Follows Script.log, where the game plugin writes the name of each NPC the player clicks."""

import threading
import time
from pathlib import Path
from typing import Callable

from khazad.settings.logs import setup_logger

log = setup_logger("WATCHER")

# The game plugin puts this in front of each name. Plugins before version 0.2 wrote only the name
MARK = "KhazadNPC:"

SECONDS_BETWEEN_LOOKS = 0.2


def watch_npc_file(callback: Callable[[str], None], log_path: Path, ready_event=None, stop_event=None):
    """Call ``callback`` with the name of each NPC that is clicked from now on, until ``stop_event`` is set.

    When several names arrived since the last look, for example during speech, only the newest is used.
    ``ready_event`` is set after the first look at the file.
    """
    script_log = _ScriptLog(log_path)
    names = _Names()
    if script_log.exists():
        log.info(f"Watching: {log_path}")
    else:
        log.warning(f"{log_path} does not exist yet. It is made when you click an NPC with the game plugin loaded.")
    if ready_event is not None:
        ready_event.set()

    stop_event = stop_event or threading.Event()
    while not stop_event.is_set():
        time.sleep(SECONDS_BETWEEN_LOOKS)
        name = names.newest(script_log.new_lines())
        if name:
            log.info(f"New NPC detected: {name}")
            try:
                callback(name)
            except Exception as exc:
                log.exception(f"Reading failed: {exc}")


class _Names:
    """Finds the NPC names in the lines. After the first marked line, lines without the mark are ignored."""

    def __init__(self):
        self._marked_only = False

    def newest(self, lines: list[str]) -> str | None:
        newest = None
        for line in lines:
            before, mark, name = line.partition(MARK)
            if mark:
                self._marked_only = True
            elif self._marked_only:
                continue
            else:
                name = before
            newest = name.strip() or newest
        return newest


class _ScriptLog:
    """Gives the lines that were added to the file since the last look.

    The bytes just before the place where reading stopped are remembered. When they changed, the file was cleared or
    replaced, and it is read from the top.
    """

    def __init__(self, path: Path):
        self._path = path
        self._position = 0
        self._before = b""  # The last bytes before the position
        self._seen = None  # What the file looked like at the last look
        self._unfinished = b""  # A last line without a line end, at the last look
        self._problem = ""
        self._started = False
        self.new_lines()

    def exists(self) -> bool:
        return self._seen is not None

    def new_lines(self) -> list[str]:
        added = self._read_new()
        if self._problem:
            return []
        if not self._started:  # Names from before the start do not count
            self._started, self._unfinished = True, b""
            return []
        *lines, rest = added.split(b"\n")
        # The rest may be half a name, so it waits one look. When nothing was added by then, it is complete
        if rest and rest == self._unfinished:
            lines.append(rest)
            rest = b""
        self._unfinished = rest
        return [line.decode("utf-8", errors="ignore") for line in lines]

    def _read_new(self) -> bytes:
        """The unfinished line of the last look, with what was added after it."""
        try:
            status = self._path.stat()
            seen = (status.st_ino, status.st_size, status.st_mtime_ns)
            if seen == self._seen:
                return self._unfinished
            with open(self._path, "rb") as f:
                f.seek(self._position - len(self._before))
                data = f.read()
                if data.startswith(self._before):
                    data = data[len(self._before) :]
                else:
                    f.seek(0)
                    data = f.read()
                    self._position, self._before, self._unfinished = 0, b"", b""
        except FileNotFoundError:
            # The place is kept: the same file may come back. A new file has other bytes there
            self._seen, self._problem = None, ""
            return self._unfinished
        except OSError as error:  # Such as a file that is in use. The next look tries again
            if str(error) != self._problem:
                self._problem = str(error)
                log.warning(f"Script.log cannot be read now: {error}")
            return self._unfinished
        self._problem = ""
        self._seen = seen
        self._position += len(data)
        self._before = (self._before + data)[-64:]
        return self._unfinished + data
