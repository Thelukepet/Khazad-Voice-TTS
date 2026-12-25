"""Tests every part of the program and speaks one sentence, for ``main.py --check``.

Players paste the report in an issue. So it has no character name in it, and the home folder is shortened.

This has to work when packages are missing. So only the standard library and modules that need nothing else are
imported at the top.
"""

# > Standard Library
import contextlib
import importlib
import locale
import os
import platform
import re
import sys
import tempfile
import time
from importlib import metadata
from pathlib import Path
from typing import Callable, Iterator, NamedTuple, Optional, TextIO

# > Local Dependencies
from khazad.app import wizard
from khazad.settings.config import ConfigManager
from khazad.settings.files import read_text, save_file
from khazad.triggers import plugin

SENTENCE = "Well met, traveller. Khazad is ready to read your quests."

ENGINES = {"cpu": "Kokoro (CPU)", "gpu": "OmniVoice (GPU)"}
_ENGINE_IDS = {"cpu": "kokoro", "gpu": "omnivoice"}

# The packages that the program imports: the name in the code, and the name to install
PACKAGES = {
    "numpy": "numpy",
    "cv2": "opencv-python",
    "PIL": "Pillow",
    "pytesseract": "pytesseract",
    "nltk": "nltk",
    "rapidfuzz": "rapidfuzz",
    "pynput": "pynput",
    "sounddevice": "sounddevice",
    "soundfile": "soundfile",
    "gradio": "gradio",
    "torch": "torch",
}
ENGINE_PACKAGES = {
    "cpu": {"spacy": "spacy", "kokoro": "kokoro"},
    "gpu": {"omnivoice": "omnivoice"},
}
# The packages above use these, or stop working with a wrong version of them. Only the version is shown
OTHER_PACKAGES = (
    "torchaudio", "openai-whisper", "en-core-web-sm", "transformers", "kernels", "accelerate", "librosa", "numba", "scipy",
    "torchcodec",  # Version 3 installed it. Transcription can fail when it is still there
)

INSTALL_AGAIN = "Run the installer again. Your own settings and voices stay."
PORTAUDIO = "Install PortAudio with your package manager (see Installation, Linux, in the README). Then check again."
SHIPPED_FILES = f"{INSTALL_AGAIN} Did you choose another place for these files? Then check [Paths] in config.ini."
TESSERACT = (
    "Install Tesseract with English (see Prerequisites in the README). Is it in another folder? "
    "Then set tesseract_cmd under [OCRSettings] in config.ini."
)
SPEECH = (
    "Are there commands in the text above? Run those. Is this the first time? Then check your internet connection. "
    f"Otherwise: {INSTALL_AGAIN}"
)
SCRIPT_LOG = "Check plugin_script_log_path under [DefaultRetailMode] in config.ini."


class Problem(Exception):
    """Something is wrong, in words for the player. ``repair`` is for when the part has a better step than its own."""

    def __init__(self, text: str, repair: str = ""):
        super().__init__(text)
        self.repair = repair


class Part(NamedTuple):
    """One part to check. ``check`` returns what it found, or raises an error."""

    name: str
    check: Callable[[], str]
    repair: str  # What to do when it does not work
    required: bool = True
    announce: str = ""  # For a part that takes long


def run(device: Optional[str] = None, play: bool = True) -> bool:
    """Print the report. Returns True when all required parts work.

    Parameters
    ----------
    device : str, optional
        ``cpu`` or ``gpu``. Without it, the engine that was chosen last.
    play : bool
        Also play the sentence. Otherwise it is only made.
    """
    with _caught_output() as (console, noise):
        report = _Report(console, noise)
        report.write(f"Khazad Voice TTS {_version()}, Python {platform.python_version()}, {platform.platform()}\n")
        folder = Part("User folder", _user_folder, "Check that you may write in this folder, and that the disk is not full.")
        if report.add(folder):
            device = device or wizard.last_engine() or "cpu"
            for part in _parts(device, play):
                report.add(part)
        else:
            report.write("The other parts were not checked, because they need this folder.")
        report.finish()
        return not report.failed


def _parts(device: str, play: bool) -> list[Part]:
    def packages() -> str:
        return _packages({**PACKAGES, **ENGINE_PACKAGES[device]})

    def speak() -> str:
        return _speech(device, play)

    return [
        Part("Packages", packages, INSTALL_AGAIN, announce="Loading the packages."),
        Part("Tesseract", _tesseract, TESSERACT),
        Part("Database", _database, SHIPPED_FILES),
        Part("Templates", _templates, SHIPPED_FILES),
        # Kokoro has its own voices
        Part("Voices", _voices, SHIPPED_FILES, required=device == "gpu"),
        # Echoes does not need these two, and Script.log is made by the first click in the game
        Part("Script.log", _script_log, SCRIPT_LOG, required=False),
        Part("Game plugin", _game_plugin, SCRIPT_LOG, required=False),
        Part(
            "Speech",
            speak,
            SPEECH,
            announce=f"Making a sentence with {ENGINES[device]}. The first time it downloads the voice model.",
        ),
    ]


# --- The report ---


@contextlib.contextmanager
def _caught_output() -> Iterator[tuple[TextIO, TextIO]]:
    """Catch what packages, and the programs that they start, write. Gives the real console and the caught text."""
    how = {"mode": "w+", "encoding": "utf-8", "errors": "replace", "buffering": 1}
    try:
        file = tempfile.TemporaryFile(**how)
    except OSError:  # The disk is full, for example. The report matters more than what packages write
        file = open(os.devnull, **how)
    with file as noise:
        try:
            console = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding=sys.stdout.encoding, errors="replace")
        except (OSError, ValueError):  # Not a real console, such as in a test
            console = contextlib.nullcontext(sys.stdout)
        sys.stdout.flush()
        saved = [(number, os.dup(number)) for number in (1, 2)]
        try:
            for number, _ in saved:
                os.dup2(noise.fileno(), number)
            with console as out, contextlib.redirect_stdout(noise), contextlib.redirect_stderr(noise):
                yield out, noise
        finally:
            for number, copy in saved:
                os.dup2(copy, number)
                os.close(copy)


class _Report:
    """Prints the result of each part, without private details."""

    def __init__(self, console: TextIO, noise: TextIO):
        self.failed: list[str] = []
        self._notes: list[str] = []
        self._name_left_out = False
        self._console = console
        self._noise = noise  # Only shown when something failed

    def write(self, text: str) -> None:
        text = _without_private_details(text)
        self._name_left_out = self._name_left_out or "(user)" in text
        print(text, file=self._console, flush=True)

    def add(self, part: Part) -> bool:
        """Check this part and print the result. Returns whether it works."""
        if part.announce:
            self.write(f"      {part.announce}")
        try:
            mark, text, repair = "OK", part.check(), ""
        except (Exception, SystemExit) as error:  # Some packages close the program when something is missing
            mark = "FAIL" if part.required else "NOTE"
            text = str(error) if isinstance(error, (Problem, ImportError)) else f"{type(error).__name__}: {error}"
            repair = getattr(error, "repair", "") or (INSTALL_AGAIN if isinstance(error, ImportError) else part.repair)
        if mark == "FAIL":
            self.failed.append(part.name)
        if mark == "NOTE":
            self._notes.append(part.name)
        self.write(f"{mark:<6}{part.name}: {_indent(text)}")
        if repair:
            self.write(f"      -> {_indent(repair)}")
        return mark == "OK"

    def finish(self) -> None:
        if not self.failed:
            notes = f" You may need this too: {', '.join(self._notes)}. See the NOTE above." if self._notes else ""
            self.write(f"\nEverything that Khazad always needs works.{notes}")
            return
        lines = [line for line in self._messages() if line.strip()][-40:]
        if lines:
            self.write("\nMessages during the check:\n" + "\n".join(lines))
        self.write(f"\nDoes not work: {', '.join(self.failed)}. Follow the steps after -> and check again.")
        if self._name_left_out:
            self.write("(user) stands for your user name. Fill it in when you copy a command.")


    def _messages(self) -> Iterator[str]:
        self._noise.flush()
        self._noise.buffer.seek(0)
        for line in self._noise.buffer.read().split(b"\n"):
            line = line.rstrip(b"\r").rpartition(b"\r")[2]  # Of a progress bar only the last step
            try:
                yield line.decode("utf-8")
            except UnicodeDecodeError:  # Other programs on Windows do not write UTF-8
                yield line.decode(locale.getpreferredencoding(False), errors="replace")


def _indent(text: str) -> str:
    return text.strip().replace("\n", "\n      ")


def _without_private_details(text: str) -> str:
    text = _without_user_name(text)
    for name in _character_names():
        # Not inside a word. A digit or _ may follow, as in the file name of a recording
        text = re.sub(rf"(?<![^\W\d_]){re.escape(name)}(?![^\W\d_])", "(character)", text, flags=re.IGNORECASE)
    return text


def _without_user_name(text: str) -> str:
    """Shorten the home folder, and leave out the name of the user in other paths."""
    slash = r"[\\/]+"  # An error message can have double backslashes
    folders = [re.escape(part) for part in re.split(slash, str(Path.home())) if part]
    if folders:
        # These names also work inside a command that the player copies
        home = "%USERPROFILE%" if sys.platform == "win32" else "$HOME"
        start = "" if re.match(r"[A-Za-z]:", str(Path.home())) else slash
        # Windows does not look at capitals
        text = re.sub(start + slash.join(folders) + r"(?![\w-])", lambda _: home, text, flags=re.IGNORECASE)
        text = re.sub(rf"({slash}){folders[-1]}(?![\w-])", r"\1(user)", text, flags=re.IGNORECASE)
    # Other ways to write the same folder, such as JANSMI~1, and the folders of Wine
    return re.sub(rf"({slash}(?:users|home){slash})[^\\/\n\"']+", r"\1(user)", text, flags=re.IGNORECASE)


def _character_names() -> set[str]:
    """Also from settings that were set aside, because the warning about a broken line quotes that line."""
    names = set()
    for file in ConfigManager.USER_DATA_DIR.glob("config.ini*"):
        with contextlib.suppress(OSError, UnicodeDecodeError):
            names.update(re.findall(r"^\s*character_name[ \t]*[=:]?[ \t]*(\S.*?)\s*$", read_text(file), re.I | re.M))
    return names


def _version() -> str:
    """The version in pyproject.toml. The one that Python knows can be older, right after an update."""
    file = Path(__file__).resolve().parents[2] / "pyproject.toml"
    found = re.search(r'^version = "(.+)"', file.read_text(encoding="utf-8"), re.M) if file.exists() else None
    return found[1] if found else "(unknown version)"


# --- The parts ---


def _user_folder() -> str:
    folder = ConfigManager.USER_DATA_DIR
    try:
        ConfigManager()  # Makes the folder and saves the settings
        test_file = folder / "check.tmp"
        save_file(test_file, "test")
        test_file.unlink()
    except OSError as error:
        raise Problem(f"{folder} cannot be used: {error}") from error
    broken = sorted(path.name for path in folder.glob("*.broken-*"))
    return f"{folder}" + (f". Broken files that were set aside: {', '.join(broken)}" if broken else "")


def _packages(needed: dict[str, str]) -> str:
    broken = []
    for module, package in needed.items():
        try:
            importlib.import_module(module)
        except (Exception, SystemExit) as error:
            reason = str(error).strip().partition("\n")[0]
            broken.append(f"{package} does not load: {reason or type(error).__name__}")
    if broken:
        # The installer cannot repair this one: on Linux it is not part of a Python package
        only_portaudio = len(broken) == 1 and "PortAudio library not found" in broken[0]
        raise Problem("\n".join(broken), PORTAUDIO if only_portaudio else "")
    versions = [f"{name} {_package_version(name) or '(unknown version)'}" for name in needed.values()]
    versions += [f"{name} {version}" for name in OTHER_PACKAGES if (version := _package_version(name))]
    return ", ".join(versions)


def _package_version(package: str) -> Optional[str]:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return None


def _tesseract() -> str:
    import cv2
    import numpy as np
    import pytesseract
    from PIL import Image

    from khazad.reading.ocr import run_ocr

    # Bright letters on a dark background, as in the quest window
    picture = np.full((60, 420, 3), 30, dtype=np.uint8)
    cv2.putText(picture, "The road is long", (15, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (230, 230, 230), 2, cv2.LINE_AA)
    command = ConfigManager().tesseract_cmd
    try:
        text = " ".join(run_ocr(Image.fromarray(picture)))
        version = pytesseract.get_tesseract_version()
    except pytesseract.TesseractNotFoundError:
        raise Problem(f"{command} was not found") from None
    if "road" not in text.lower():
        raise Problem(f"{command} read '{text}' in a picture that says 'The road is long'")
    return f"{version} reads text ({command})"


def _database() -> str:
    from khazad.quests.database import NPCDatabaseSQLite

    database = NPCDatabaseSQLite()
    npcs, titles = len(database.all_names), database.title_count
    if not npcs or not titles:
        raise Problem(f"it is not complete: {npcs} NPCs and {titles} quest titles")
    return f"{npcs} NPCs and {titles} quest titles"


def _templates() -> str:
    from khazad.screen.templates import DEFAULT_FILES, load_default_templates, load_own_templates

    missing = [mode for mode in DEFAULT_FILES if load_default_templates(mode, 1.0) is None]
    if missing:
        raise Problem(f"pictures to find the quest window are missing for {' and '.join(missing)}")
    own = [mode for mode in DEFAULT_FILES if load_own_templates(mode)]
    return "complete" + (f". Your own calibration is used for {' and '.join(own)}" if own else "")


def _voices() -> str:
    from khazad.voices.kokoro_voices import KokoroVoices
    from khazad.voices.library import load_all_voices

    library = load_all_voices()
    if not library.get("narrator"):
        raise Problem("no recordings for the narrator. Only OmniVoice (GPU) uses them")
    empty = [group for group in KokoroVoices.VOICES if not library.get(group)]
    note = f". The narrator speaks for {', '.join(empty)}, which have none" if empty else ""
    return f"{sum(map(len, library.values()))} recordings in {len(library)} groups{note}"


def _script_log() -> str:
    path = ConfigManager().script_log_path
    if not path.parent.is_dir():
        raise Problem(
            f"the folder of the game was not found: {path.parent}",
            f"Only needed for Retail and Static. Start the game once. {SCRIPT_LOG}",
        )
    if not path.exists():
        raise Problem(
            f"{path} does not exist yet",
            "Only needed for Retail and Static. Load the plugin getNPCName in the game and click an NPC.",
        )
    with open(path, "rb") as file:
        file.read(1)
    changed = time.strftime("%Y-%m-%d %H:%M", time.localtime(path.stat().st_mtime))
    return f"{path}, last written {changed}"


def _game_plugin() -> str:
    installed, shipped = plugin.installed_version(), plugin.shipped_version()
    if installed is None:
        raise Problem(
            "not installed",
            "Only needed for Retail and Static. Choose Install LOTRO Plugin in the menu, "
            "or run main.py --install-retail-plugin.",
        )
    if installed < shipped:
        raise Problem(
            f"version {_dotted(installed)} is older than {_dotted(shipped)}",
            "Start Retail or Static once, which updates it. Then restart the game.",
        )
    return f"version {_dotted(installed)}"


def _dotted(version: tuple[int, ...]) -> str:
    return ".".join(map(str, version))


def _speech(device: str, play: bool) -> str:
    from khazad.speech.base import explain, is_silent
    from khazad.speech.engines import get_tts_backend

    try:
        engine = get_tts_backend(device)
        if engine.backend_id != _ENGINE_IDS[device]:  # Another engine took over, and the notice says why
            raise Problem(engine.notice, f"{INSTALL_AGAIN} Or choose CPU (Kokoro) at the start.")
        start = time.monotonic()
        audio = engine.generate(SENTENCE, engine.pick_narrator_voice()[0])
        took = time.monotonic() - start
    except Problem:
        raise
    except (Exception, SystemExit) as error:
        raise Problem(explain(error)) from error
    if is_silent(audio):
        raise Problem(f"{ENGINES[device]} made no sound")

    made = f"{ENGINES[device]} made {len(audio) / engine.samplerate:.1f} seconds of speech in {took:.1f} seconds"
    note = f"\n{engine.notice}" if engine.notice else ""
    if not play:
        return f"{made}. It was not played{note}"
    try:
        from khazad.speech.playback import chosen_volume, play_audio

        play_audio(audio, engine.samplerate, volume=chosen_volume(engine.backend_id))
    except Exception as error:
        raise Problem(
            f"{made}, but it could not be played: {explain(error)}",
            "Check that a speaker or headphones are on and chosen in the sound settings of your computer.",
        ) from error
    return f"{made} and played it. Did you hear nothing? Then check the volume and the chosen speaker{note}"
