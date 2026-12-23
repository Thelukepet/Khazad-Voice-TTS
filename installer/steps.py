"""Installs Khazad in the folder that it is in. This is the one list of steps for Windows and Linux.

`Linux/install.sh`, `Windows/install.bat` and the Windows program (setup.py) all run this file. They only differ in how
they find Python and how they ask questions.

It ends with 0 when Khazad works, 1 when a step failed, and 3 when everything is installed but the check found a problem.

Any version of Python 3 must be able to read this file and graphics.py, because it explains which version is needed.
"""

import argparse
import ctypes.util
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, List, NamedTuple, Optional

import graphics

READY, FAILED, NOT_READY = 0, 1, 3

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OLDEST_PYTHON, NEWEST_PYTHON = (3, 10), (3, 12)  # The same as requires-python in pyproject.toml

DOWNLOAD_HELP = (
    "Check your internet connection and the free space on your disk (3 GB for the CPU, 8 GB for a graphics card). "
    "Then run the installer again."
)
LINUX_PACKAGES = {  # Tesseract, PortAudio and FFmpeg
    "apt": ("sudo apt install", "tesseract-ocr", "libportaudio2", "ffmpeg"),
    "dnf": ("sudo dnf install", "tesseract", "portaudio", "ffmpeg"),
    "pacman": ("sudo pacman -S", "tesseract tesseract-data-eng", "portaudio", "ffmpeg"),
}
WINDOWS_SHORTCUTS = [  # Name, arguments, description
    ("Khazad Voice (Retail)", "main.py --mode retail", "Khazad Voice - Retail Mode"),
    ("Khazad Voice (Echoes)", "main.py --mode echoes", "Khazad Voice - Echoes of Angmar"),
    ("Khazad Voice (Static)", "main.py --mode static", "Khazad Voice - Static Quest Window"),
    ("Khazad Voice Lab", "main.py --voice-lab", "Khazad Voice Lab"),
]


class InstallError(Exception):
    """A step did not work. The text is for the player."""


class Step(NamedTuple):
    name: str
    run: Callable[[], None]
    help: str  # What the player can do when it fails
    required: bool = True


def say(text: str = "") -> None:
    print(text, flush=True)  # At once, so that it stays in order with what other programs print


def run_command(command: List[str], cwd: Path) -> int:
    """Run a program that prints to the same window. Returns its exit code."""
    say("$ " + " ".join(command).partition("\n")[0])
    try:
        return subprocess.call(command, cwd=str(cwd))
    except OSError as error:
        say(str(error))
        return 1


def check_python(version: tuple = sys.version_info, bits_64: bool = sys.maxsize > 2**32) -> None:
    """Refuse a Python that the packages do not support, before anything large is downloaded."""
    if OLDEST_PYTHON <= tuple(version[:2]) <= NEWEST_PYTHON and bits_64:
        return
    kind = "" if bits_64 else ", 32-bit"
    raise InstallError(
        f"This is Python {version[0]}.{version[1]}{kind} ({sys.executable}).\n"
        "Khazad needs Python 3.12 (64-bit). Versions 3.10 and 3.11 also work, but 3.13 and newer do not: "
        "the voice engine Kokoro does not support them.\n"
        "Install Python 3.12 next to the version you have, and run the installer again.\n"
        "Windows: https://www.python.org/downloads/release/python-31210/\n"
        "Linux: your package manager, pyenv or uv. Then: ./Linux/install.sh --python-bin <path to python3.12>"
    )


class Installation:
    """The steps, for one folder.

    Parameters
    ----------
    choice : int
        The graphics choice, a key of ``graphics.CHOICES``.
    run : callable
        Runs a command in a folder and returns the exit code. Tests give an imitation.
    uv : str, optional
        Path of uv. With it, uv makes the environment and installs the packages. Otherwise pip does.
    fresh : bool
        Make the Python environment again, also when the old one works.
    sound : bool
        Play the sentence of the check. Without it, the sentence is only made.
    """

    def __init__(
        self,
        folder: Path,
        choice: int,
        run: Callable[[List[str], Path], int] = run_command,
        uv: Optional[str] = None,
        fresh: bool = False,
        platform: str = sys.platform,
        sound: bool = True,
    ):
        self.folder = folder
        self.choice = choice
        self.device = "cpu" if choice == graphics.CPU else "gpu"
        self.uv = uv
        self.fresh = fresh
        self.sound = sound
        self.windows = platform == "win32"
        self.venv = folder / "venv"
        self.python = self.venv / ("Scripts/python.exe" if self.windows else "bin/python")
        self._run_command = run

    def install(self) -> int:
        """Do all steps. A required step that fails stops the installation. Returns READY, FAILED or NOT_READY."""
        steps = self.steps()
        for number, step in enumerate(steps, 1):
            say(f"\n[{number}/{len(steps) + 1}] {step.name}")
            try:
                step.run()
            except (InstallError, OSError) as error:
                if step.required:
                    say(f"\n[ERROR] The installation failed at step {number}: {step.name}\n{error}\n{step.help}")
                    return FAILED
                say(f"[NOTE] {error}\n{step.help}")
        say(f"\n[{len(steps) + 1}/{len(steps) + 1}] Testing the Axe (checking every part)")
        return self.check()

    def steps(self) -> List[Step]:
        return [
            Step("Counting the Tools (Tesseract and FFmpeg)", self.look_for_programs, "", required=False),
            Step(
                "Igniting the Forge (Python environment)",
                self.make_environment,
                "On Debian and Ubuntu, install the package python3.12-venv first."
                if not self.windows
                else "Close Khazad and every window that uses it. Then run the installer again.",
            ),
            Step("Summoning the Voice (PyTorch, a large download)", self.install_torch, DOWNLOAD_HELP),
            Step("Finalizing the Craft (all other packages)", self.install_packages, DOWNLOAD_HELP),
            Step(
                "Teaching the Runes (sentence data)",
                self.fetch_sentence_data,
                "The sentence data was not downloaded. Khazad tries again when it reads the first quest.",
                required=False,
            ),
            Step(
                "Opening the Gates (shortcuts)",
                self.make_shortcuts,
                f"You can start Khazad with the files in {self.folder / ('Windows' if self.windows else 'Linux')}",
                required=False,
            ),
        ]

    def check(self) -> int:
        """Let Khazad test itself, with the voice engine that belongs to the graphics choice."""
        command = [self.python, "main.py", "--check", "--device", self.device, *([] if self.sound else ["--no-sound"])]
        return READY if self._run(*command) == 0 else NOT_READY

    def _run(self, *command) -> int:
        return self._run_command([str(part) for part in command], self.folder)

    def _must_run(self, *command) -> None:
        code = self._run(*command)
        if code != 0:
            raise InstallError(f"This command failed with code {code}: {' '.join(map(str, command))}")

    def _pip(self, action: str, *arguments) -> list:
        if self.uv:
            return [self.uv, "pip", action, "--python", self.python, *arguments]
        return [self.python, "-m", "pip", action, *(["-y"] if action == "uninstall" else []), *arguments]

    # --- The steps ---

    def look_for_programs(self) -> None:
        """These are not Python packages. The check at the end says whether Tesseract works."""
        if self.windows:
            places = [Path(rf"C:\Program Files{kind}\Tesseract-OCR\tesseract.exe") for kind in ("", " (x86)")]
            if not shutil.which("tesseract") and not any(place.exists() for place in places):
                say("[NOTE] Tesseract was not found. Khazad needs it to read the screen. Install it from:")
                say("       https://github.com/UB-Mannheim/tesseract/wiki")
            if not shutil.which("ffmpeg"):
                # Only Voice Lab uses it, so a failure is no problem
                winget = ["winget", "install", "-e", "--id", "Gyan.FFmpeg"]
                self._run(*winget, "--accept-source-agreements", "--accept-package-agreements")
            return

        present = [shutil.which("tesseract"), ctypes.util.find_library("portaudio"), shutil.which("ffmpeg")]
        missing = [name for name, found in zip(("Tesseract", "PortAudio", "FFmpeg"), present) if not found]
        if not missing:
            return
        say(f"[NOTE] Not found: {', '.join(missing)}. Tesseract reads the screen, PortAudio plays the sound, and")
        say("       Voice Lab uses FFmpeg for recordings.")
        for manager, (install, *packages) in LINUX_PACKAGES.items():
            if shutil.which(manager):
                needed = [package for package, found in zip(packages, present) if not found]
                say(f"       To install: {install} {' '.join(needed)}")
                break

    def make_environment(self) -> None:
        """Keep an environment that works. Otherwise make a new one."""
        supported = f"import sys; sys.exit(not {OLDEST_PYTHON} <= sys.version_info[:2] <= {NEWEST_PYTHON})"
        if not self.fresh and self.python.exists() and self._run(self.python, "-c", supported) == 0:
            say("The environment is already there and works. It is kept.")
        else:
            if self.venv.exists():
                say(f"Removing the old environment {self.venv}")
                shutil.rmtree(str(self.venv))
            if self.uv:
                self._must_run(self.uv, "venv", self.venv, "--python", sys.executable)
            else:
                self._must_run(sys.executable, "-m", "venv", self.venv)
        if not self.uv:
            # An environment that uv made has no pip
            self._must_run(self.python, "-m", "ensurepip", "--upgrade")
            self._run(*self._pip("install", "--upgrade", "pip"))

    def install_torch(self) -> None:
        import versions  # Not at the top: only newer versions of Python can read it

        platform = "win32" if self.windows else "linux"
        self._must_run(*self._pip("install", *versions.torch_arguments(self.choice, platform)))

    def install_packages(self) -> None:
        # Version 3 installed torchcodec. Khazad does not need it. But transformers loads it when it is there, and that
        # stops writing out a voice recording on a computer without the libraries of FFmpeg
        self._run(*self._pip("uninstall", "torchcodec"))
        self._must_run(*self._pip("install", "-r", self.folder / "installer" / "requirements.txt"))

    def fetch_sentence_data(self) -> None:
        self._must_run(
            self.python, "-c", "import sys; from khazad.reading.sentences import prepare; sys.exit(not prepare())"
        )

    def make_shortcuts(self) -> None:
        # The command `khazad`. With -e it runs the files in this folder, so an update needs no new installation
        command_failed = self._run(*self._pip("install", "--no-deps", "-e", self.folder)) != 0
        if self.windows:
            shortcuts = windows_shortcuts(self.folder, self.python)
            if self._run("powershell", "-NoProfile", "-Command", shortcuts) != 0:
                write_batch_files(self.folder, windows_desktop())
        else:
            write_desktop_files(self.folder, Path.home() / ".local" / "share" / "applications")
        if command_failed:
            raise InstallError("The command `khazad` could not be made. The shortcuts were made.")


def write_desktop_files(folder: Path, target: Path) -> None:
    """The entries in the menu of a Linux desktop."""
    entries = [
        ("Khazad Voice TTS (LOTRO)", "Immersive AI Narrator for The Lord of the Rings Online", "start_lotro.sh"),
        ("Khazad Voice TTS (EOA)", "Immersive AI Narrator for The Lord of the Rings Online", "start_eoa.sh"),
        ("Khazad Voice TTS Configuration Suite", "TTS engine configuration", "configure.sh"),
    ]
    target.mkdir(parents=True, exist_ok=True)
    for name, comment, script in entries:
        text = (
            "[Desktop Entry]\n"
            f"Name={name}\n"
            f"Comment={comment}\n"
            f"Path={folder}\n"
            f'Exec="{folder}/Linux/{script}"\n'
            f"Icon={folder}/installer/logo.jpg\n"
            "Terminal=true\n"
            "Type=Application\n"
            "Categories=Game;\n"
        )
        (target / f"{name}.desktop").write_text(text, encoding="utf-8")


def windows_desktop() -> Path:
    """OneDrive can keep the desktop in its own folder."""
    for home in (os.environ.get("OneDrive"), Path.home()):
        if home and (Path(home) / "Desktop").is_dir():
            return Path(home) / "Desktop"
    raise InstallError("The desktop was not found, so there are no shortcuts.")


def write_batch_files(folder: Path, desktop: Path) -> None:
    """Shortcuts for a computer where PowerShell is not allowed."""
    for name, arguments, _ in WINDOWS_SHORTCUTS:
        text = f'@echo off\ntitle {name}\ncd /d "{folder}"\nvenv\\Scripts\\python.exe {arguments}\npause\n'
        # In the letters that a command window uses. "mbcs" only exists on Windows
        encoding = "mbcs" if sys.platform == "win32" else "utf-8"
        with open(str(desktop / f"{name}.bat"), "w", encoding=encoding, newline="\r\n") as file:
            file.write(text)


def windows_shortcuts(folder: Path, python: Path) -> str:
    """The PowerShell commands that make the shortcuts on the desktop."""

    def quoted(text) -> str:
        return "'" + str(text).replace("'", "''") + "'"

    lines = [
        "$ErrorActionPreference = 'Stop'",
        "$shell = New-Object -ComObject WScript.Shell",
        # Asks Windows where the desktop is, because OneDrive can move it
        "$desktop = [Environment]::GetFolderPath('Desktop')",
    ]
    icon = folder / "logo.ico"
    for name, arguments, description in WINDOWS_SHORTCUTS:
        lines += [
            f"$link = $shell.CreateShortcut((Join-Path $desktop {quoted(name + '.lnk')}))",
            f"$link.TargetPath = {quoted(python)}",
            f"$link.Arguments = {quoted(arguments)}",
            f"$link.WorkingDirectory = {quoted(folder)}",
            f"$link.Description = {quoted(description)}",
            *([f"$link.IconLocation = {quoted(icon)}"] if icon.exists() else []),
            "$link.Save()",
        ]
    return "\n".join(lines)


def ask_choice(suggestion: int, card: Optional[graphics.Card], ask: Callable[[str], str] = input) -> int:
    say("\n==================================================")
    say("           SELECT YOUR GRAPHICS CARD")
    say("==================================================")
    say(f"Found: {card}" if card else "No NVIDIA graphics card was found.")
    say()
    for number, (title, description) in graphics.CHOICES.items():
        say(f"[{number}] {title}\n    {description}")
    say()
    while True:
        try:
            answer = ask(f"Enter 1, 2, 3 or 4, or press Enter for {suggestion}: ").strip()
        except EOFError:  # Nobody can answer
            return suggestion
        if not answer:
            return suggestion
        if answer.isdecimal() and int(answer) in graphics.CHOICES:
            return int(answer)
        say(f"'{answer}' is not one of the choices.")


def pick_choice(folder: Path, card: Optional[graphics.Card], questions: bool) -> int:
    """The earlier choice stays, unless it does not work on this card."""
    choice = graphics.earlier_choice(folder)
    if choice and not graphics.fits(choice, card):
        say(f"[NOTE] Your earlier choice, {graphics.CHOICES[choice].title}, does not work on {card.name}.")
        choice = None
    choice = choice or graphics.suggest(card)
    return ask_choice(choice, card) if questions else choice


def report(result: int, device: str, windows: bool = sys.platform == "win32") -> None:
    """The last message, for a result other than FAILED. That one has been explained already."""
    line = "=" * 50
    if result == READY:
        say(f"\n{line}\n           INSTALLATION COMPLETE!\n{line}")
        say("The Khazad Voice TTS is ready. README.md explains how to start, and when calibration is needed.")
    elif result == NOT_READY:
        check = r"Windows\check.bat" if windows else "./Linux/check.sh"
        say(f"\n{line}\n     INSTALLED, BUT NOT READY YET\n{line}")
        say("The check above found something that does not work. Do what it says after ->")
        say(f"Then check again with {check} --device {device}. You do not need to install again, unless the check says so.")


def main(arguments: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Installs Khazad Voice TTS in the folder that it is in.")
    parser.add_argument("--graphics", type=int, choices=list(graphics.CHOICES), help="the choice in the menu")
    parser.add_argument("--no-questions", action="store_true", help="take the earlier or the suggested choice")
    parser.add_argument("--fresh", action="store_true", help="make the Python environment again")
    parser.add_argument("--only-check", action="store_true", help="install nothing, only check what is there")
    parser.add_argument("--uv", help="path of uv, to use it instead of pip")
    parser.add_argument("--no-sound", action="store_true", help="do not play the sentence of the check")
    options = parser.parse_args(arguments)

    try:
        check_python()
        if options.only_check:
            choice = graphics.earlier_choice(PROJECT_ROOT) or graphics.CPU
        else:
            choice = options.graphics or pick_choice(PROJECT_ROOT, graphics.find_card(), not options.no_questions)
            graphics.remember_choice(PROJECT_ROOT, choice)
        installation = Installation(
            PROJECT_ROOT, choice, uv=options.uv, fresh=options.fresh, sound=not options.no_sound
        )
        result = installation.check() if options.only_check else installation.install()
    except InstallError as error:
        say(f"\n[ERROR] {error}")
        return FAILED
    except OSError as error:
        say(f"\n[ERROR] {error}\nCheck that you may write in {PROJECT_ROOT}, and that the disk is not full.")
        return FAILED
    except KeyboardInterrupt:
        say("\n[ERROR] The installation was stopped. Run the installer again to finish it.")
        return FAILED
    report(result, installation.device)
    return result


if __name__ == "__main__":
    sys.exit(main())
