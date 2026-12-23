"""Drives the whole program in a test, without a game, speakers, or a voice engine.

Only the outside world is replaced: mouse and keyboard, the screen, the speakers, the clock and the
voice engine. Everything between a trigger and the spoken text is the real program.
"""

import enum
import functools
import importlib.util
import shutil
import sys
import threading
import time
import types
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

from khazad.triggers.script_log import MARK

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RETAIL_SHOTS = PROJECT_ROOT / "experiments" / "test_screenshots"
ECHOES_SHOTS = PROJECT_ROOT / "experiments" / "eoa_screenshots"

# A retail quest window with a short text, and what it says
LHAN_GARAN = RETAIL_SHOTS / "Screenshot 2026-10-11 194352.png"
LHAN_GARAN_TEXT = (
    "'Lhan Garan is our home astride the Wadewater, due north-west of here. "
    "Together with the folk of Mossward we built a simple dirt road between our "
    "communities.'"
)
# Around the quest text in that screenshot: x, y, width, height
LHAN_GARAN_BOX = (365, 340, 415, 80)

needs_tesseract = pytest.mark.skipif(
    shutil.which("tesseract") is None
    and not Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe").exists(),
    reason="Tesseract is not installed",
)


def fault(audit_id: str, what: str, raises=AssertionError):
    """Mark a test that states the right behaviour while the program still does it wrong.

    The ID is the one in docs/2.0/AUDIT.md. The test must fail with ``raises``. Once the fault is
    fixed the run fails with "XPASS(strict)": remove the mark then.
    """
    return pytest.mark.xfail(strict=True, raises=raises, reason=f"{audit_id}: {what}")


def wait_until(condition, timeout: float = 20.0) -> bool:
    """Wait until ``condition()`` is true. Returns False when that takes longer than ``timeout``."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.01)
    return bool(condition())


# --- Mouse and keyboard ---


Key = enum.Enum("Key", "f6 f7 f8 f12 page_up left right")
Button = enum.Enum("Button", "left middle right x1 x2")


class KeyCode:
    """A key with a character. ``char`` is None for a key that has none."""

    def __init__(self, char):
        self.char = char


class _Listener:
    """Stands in for a pynput listener. Tests press keys through ``press_key`` and ``click``."""

    active = []

    def __init__(self, **callbacks):
        self.callbacks = callbacks

    def start(self):
        _Listener.active.append(self)

    def stop(self):
        if self in _Listener.active:
            _Listener.active.remove(self)


def _send(event: str, *args) -> None:
    for listener in list(_Listener.active):
        if event in listener.callbacks:
            listener.callbacks[event](*args)


def press_key(key) -> None:
    _send("on_press", key)
    _send("on_release", key)


def click(button: Button) -> None:
    _send("on_click", 0, 0, button, True)
    _send("on_click", 0, 0, button, False)


def release_input() -> None:
    _Listener.active.clear()


def install_fake_input() -> None:
    """Replace pynput, which needs a real desktop as soon as it is imported."""
    keyboard = types.ModuleType("pynput.keyboard")
    keyboard.Key, keyboard.KeyCode, keyboard.Listener = Key, KeyCode, _Listener
    mouse = types.ModuleType("pynput.mouse")
    mouse.Button, mouse.Listener = Button, _Listener
    pynput = types.ModuleType("pynput")
    pynput.keyboard, pynput.mouse = keyboard, mouse
    sys.modules.update(
        {"pynput": pynput, "pynput.keyboard": keyboard, "pynput.mouse": mouse}
    )


# --- Clock ---


class Clock:
    """Stands in for the ``time`` module: waits are short, and a test can move time forward.

    After ``close()`` every wait ends the thread that waits. The main loop sees Ctrl+C, as when a
    user closes the program.
    """

    def __init__(self):
        self.offset = 0.0
        self.closed = False
        self.main_thread = None

    def time(self) -> float:
        return time.time() + self.offset

    def monotonic(self) -> float:
        return time.monotonic() + self.offset

    def advance(self, seconds: float) -> None:
        self.offset += seconds

    def sleep(self, seconds: float) -> None:
        time.sleep(min(seconds, 0.005))
        if self.closed:
            if threading.current_thread() is self.main_thread:
                raise KeyboardInterrupt
            raise SystemExit


# --- Voice and speakers ---


class FakeVoice:
    """A voice engine whose voice IDs say whom they were picked for, such as ``Male Dwarf``."""

    samplerate = 24000
    notice = ""

    def __init__(self):
        self.backend_id = "kokoro"
        self.seconds = 0.0
        self.made = {}
        self.before_generate = lambda text: None

    def pick_voice(self, gender, race):
        return f"{gender} {race}", f"{race}_{gender}".lower()

    def pick_default_voice(self):
        return "narrator", "narrator"

    def pick_narrator_voice(self):
        return "narrator", "narrator"

    def generate(self, text, voice_id):
        self.before_generate(text)
        # Every clip has its own length, so the speaker can tell which one it plays
        length = int(self.seconds * self.samplerate) + 100 + len(self.made)
        self.made[length] = (text, voice_id)
        return np.ones(length, dtype=np.float32)


class FakeSpeaker:
    """Records what reaches the sound card."""

    def __init__(self, monkeypatch, voice: FakeVoice):
        monkeypatch.setattr("sounddevice.play", self.play)
        monkeypatch.setattr("sounddevice.stop", self.stop)
        self.voice = voice
        self.heard = []
        self.loudness = []
        self.stops = 0

    def play(self, audio, samplerate):
        self.heard.append(self.voice.made[len(audio)])
        self.loudness.append(float(np.max(np.abs(audio))))

    def stop(self):
        self.stops += 1

    @property
    def text(self) -> str:
        return " ".join(text for text, _ in self.heard)

    @property
    def voices(self) -> set:
        return {voice for _, voice in self.heard}


# --- Screen ---


class FakeScreen:
    """What the game shows. ``show_later`` puts another picture up after some screen grabs."""

    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.grabs = 0
        self.fail = False
        self._later = None
        self.show(np.zeros((1440, 2560, 3), dtype=np.uint8))
        monkeypatch.setattr("PIL.ImageGrab.grab", self.grab)

    def show(self, picture) -> None:
        """``picture`` is a screenshot file or a BGR array."""
        if isinstance(picture, Path):
            picture = cv2.imread(str(picture))
        self.image = Image.fromarray(cv2.cvtColor(picture, cv2.COLOR_BGR2RGB))

    def show_later(self, picture, after_grabs: int) -> None:
        self._later = (after_grabs, picture)

    def grab(self, *args, **kwargs):
        if self.fail:
            raise OSError("screen grab failed")
        if self._later and self.grabs >= self._later[0]:
            self.show(self._later[1])
            self._later = None
        self.grabs += 1
        return self.image


# --- The program ---


class App:
    """The running narrator, started through ``main.py`` as a launcher script does."""

    def __init__(self, monkeypatch, database, script_log: Path):
        from khazad.triggers.script_log import watch_npc_file

        self.monkeypatch = monkeypatch
        self.voice = FakeVoice()
        self.speaker = FakeSpeaker(monkeypatch, self.voice)
        self.screen = FakeScreen(monkeypatch)
        self.clock = Clock()
        self.script_log = script_log
        self.thread = None
        self.error = None
        self._threads_before = set(threading.enumerate())

        report = threading.excepthook
        monkeypatch.setattr(
            threading,
            "excepthook",
            # SystemExit is how the clock ends the threads of the program
            lambda args: None if args.exc_type is SystemExit else report(args),
        )

        monkeypatch.setattr("khazad.app.modes.time", self.clock)
        monkeypatch.setattr("khazad.speech.speaker.time", self.clock)
        monkeypatch.setattr("khazad.triggers.script_log.time", self.clock)
        monkeypatch.setattr("khazad.app.modes.NPCDatabaseSQLite", lambda: database)
        monkeypatch.setattr(
            "khazad.app.modes.get_tts_backend", lambda device_choice: self.voice
        )
        # The name of an NPC clicked before the watcher is ready would be missed
        self.watching = threading.Event()
        monkeypatch.setattr(
            "khazad.app.modes.watch_npc_file",
            functools.partial(watch_npc_file, ready_event=self.watching),
        )
        self.listening = threading.Event()
        monkeypatch.setattr("khazad.app.modes.listen", self._listen)

    def _listen(self, actions):
        from khazad.triggers.keys import listen

        listeners = listen(actions)
        self.listening.set()
        return listeners

    def start(self, *arguments: str) -> None:
        import main

        self.monkeypatch.setattr(
            sys, "argv", ["main.py", *arguments, "--device", "cpu"]
        )

        def run():
            try:
                main.main()
            except BaseException as exc:
                self.error = exc

        self.thread = threading.Thread(target=run, daemon=True)
        self.clock.main_thread = self.thread
        self.thread.start()

        def ready():
            return self.listening.is_set() and ("echoes" in arguments or self.watching.is_set())

        # Not an assert: that would count as the failure a known fault expects
        if not wait_until(lambda: ready() or self.error) or self.error:
            raise RuntimeError(f"The program did not start: {self.error!r}")

    @property
    def running(self) -> bool:
        return self.thread.is_alive()

    def click_npc(self, name: str) -> None:
        """The game plugin writes the name of the clicked NPC to Script.log."""
        self.write_log(f"{MARK} {name}")

    def write_log(self, line: str) -> None:
        with open(self.script_log, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def close(self) -> None:
        self.clock.closed = True
        press_key(Key.f12)
        for thread in set(threading.enumerate()) - self._threads_before:
            thread.join(10)
            if thread.is_alive():
                raise RuntimeError(f"{thread} did not stop")
        release_input()


def load_installer_module(name: str):
    """A module from the folder `installer`, which is not a package."""
    spec = importlib.util.spec_from_file_location(f"installer_{name}", PROJECT_ROOT / "installer" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
