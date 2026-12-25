"""``main.py --check``: what it reports, and that the report can be pasted in public."""

import importlib
import re
import subprocess
import sys
import types
from pathlib import Path

import numpy as np
import pytest

import main
from khazad.app import self_check
from khazad.triggers import plugin
from tests.driver import PROJECT_ROOT, FakeSpeaker, FakeVoice, needs_tesseract

pytestmark = needs_tesseract


@pytest.fixture
def computer(monkeypatch, tmp_path, restart):
    """A computer on which everything works. The large packages and the voice engine are stand-ins."""
    return Computer(monkeypatch, tmp_path, restart())


class Computer:
    def __init__(self, monkeypatch, tmp_path, settings):
        self.monkeypatch = monkeypatch
        self.settings = settings
        for name in ("torch", "spacy", "kokoro", "omnivoice", "gradio"):
            monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
        self.voice = FakeVoice()
        self.speaker = FakeSpeaker(monkeypatch, self.voice)
        self.engines = []
        monkeypatch.setattr("khazad.speech.engines.get_tts_backend", self._start_engine)
        monkeypatch.setattr("khazad.speech.playback.time.sleep", lambda seconds: None)
        self.game = tmp_path / "game"
        self.game.mkdir()
        self.script_log = self.game / "Script.log"
        self.script_log.write_text("")
        settings.change("DefaultRetailMode", {"plugin_script_log_path": self.script_log})
        plugin.install()

    def _start_engine(self, device):
        self.engines.append(device)
        return self.voice

    def check(self, capsys, *arguments) -> tuple[int, dict[str, str], str]:
        """Run the program. Returns the exit code, the result of each part, and the whole text."""
        self.monkeypatch.setattr(sys, "argv", ["main.py", "--check", *arguments])
        self.monkeypatch.setattr("builtins.input", lambda prompt="": pytest.fail("The check may not ask anything"))
        with pytest.raises(SystemExit) as end:
            main.main()
        text = capsys.readouterr().out
        return end.value.code, {name: mark for mark, name in re.findall(r"^(OK|FAIL|NOTE) +([^:]+):", text, re.M)}, text


ALL_PARTS = {
    "User folder", "Packages", "Tesseract", "Database", "Templates", "Voices", "Script.log", "Game plugin", "Speech",
}  # fmt: skip


def test_everything_works(computer, capsys):
    code, parts, text = computer.check(capsys)
    assert parts == dict.fromkeys(ALL_PARTS, "OK"), text
    assert code == 0
    assert computer.speaker.text == self_check.SENTENCE


def test_the_sentence_is_made_but_not_played(computer, capsys):
    code, parts, _ = computer.check(capsys, "--no-sound")
    assert (code, parts["Speech"]) == (0, "OK")
    assert len(computer.voice.made) == 1
    assert computer.speaker.heard == []


def test_the_engine_is_the_last_choice_or_the_argument(computer, capsys):
    computer.check(capsys)
    computer.settings.change("Wizard", {"device": "gpu"})
    computer.voice.backend_id = "omnivoice"
    _, _, text = computer.check(capsys)
    assert "OmniVoice (GPU) made" in text
    computer.voice.backend_id = "kokoro"
    computer.check(capsys, "--device", "cpu")
    assert computer.engines == ["cpu", "gpu", "cpu"]


def _no_database(computer):
    computer.settings.change("Paths", {"npc_data_path": computer.game / "npc_data.csv"})


def _no_templates(computer):
    computer.settings.change("Paths", {"templates_dir": computer.game / "templates"})


def _no_tesseract(computer):
    computer.settings.tesseract_cmd = str(computer.game / "tesseract")
    computer.monkeypatch.setattr("khazad.reading.ocr._ocr_initialized", False)


def _no_package(computer):
    computer.monkeypatch.setitem(sys.modules, "spacy", None)


def _no_portaudio(computer):
    """On Linux, `import sounddevice` fails without it."""
    load = importlib.import_module

    def fail(name):
        if name == "sounddevice":
            raise OSError("PortAudio library not found")
        return load(name)

    computer.monkeypatch.setattr("khazad.app.self_check.importlib.import_module", fail)


def _engine_error(computer):
    def fail(text):
        raise RuntimeError("not enough memory")

    computer.voice.before_generate = fail


def _engine_closes_the_program(computer):
    computer.monkeypatch.setattr("khazad.speech.engines.get_tts_backend", lambda device: sys.exit(1))


def _silence(computer):
    computer.voice.generate = lambda text, voice_id: np.zeros(100, dtype=np.float32)


def _failed_calculation(computer):
    computer.voice.generate = lambda text, voice_id: np.full(100, np.nan, dtype=np.float32)


def _no_sound_device(computer):
    def fail(audio, samplerate):
        raise OSError("no default output device")

    computer.monkeypatch.setattr("sounddevice.play", fail)


@pytest.mark.parametrize(
    "break_it, part, said",
    [
        (_no_database, "Database", "Run the installer again"),
        (_no_templates, "Templates", "Run the installer again"),
        (_no_tesseract, "Tesseract", "Install Tesseract"),
        (_no_package, "Packages", "spacy does not load"),
        (_no_portaudio, "Packages", "Install PortAudio"),
        (_engine_error, "Speech", "not enough memory"),
        (_engine_closes_the_program, "Speech", "closed the program"),
        (_silence, "Speech", "made no sound"),
        (_failed_calculation, "Speech", "made no sound"),
        (_no_sound_device, "Speech", "could not be played: no default output device"),
    ],
)
def test_a_required_part_that_is_broken(computer, capsys, monkeypatch, break_it, part, said):
    # Restored after the test, so that a later test finds Tesseract again
    monkeypatch.setattr("pytesseract.pytesseract.tesseract_cmd", "tesseract")
    break_it(computer)
    code, parts, text = computer.check(capsys)
    assert code == 1
    assert [name for name, mark in parts.items() if mark != "OK"] == [part], text
    assert said in text
    assert "      -> " in text
    assert f"Does not work: {part}." in text


def test_another_engine_that_takes_over_is_a_failure(computer, capsys):
    computer.voice.notice = "OmniVoice (GPU) could not start, so Kokoro (CPU) speaks. Reason: no card"
    code, parts, text = computer.check(capsys, "--device", "gpu")
    assert (code, parts["Speech"]) == (1, "FAIL")
    assert "Reason: no card" in text


@pytest.mark.parametrize("device, code, mark", [("cpu", 0, "NOTE"), ("gpu", 1, "FAIL")])
def test_only_omnivoice_needs_the_recordings(computer, capsys, device, code, mark):
    computer.settings.change("Paths", {"ref_audio_dir": computer.game / "voices"})
    computer.voice.backend_id = {"cpu": "kokoro", "gpu": "omnivoice"}[device]
    found, parts, _ = computer.check(capsys, "--device", device)
    assert (found, parts["Voices"]) == (code, mark)


def test_right_after_the_installation_nothing_fails(computer, capsys):
    """The game has not made Script.log yet, and the plugin comes later. Echoes needs neither."""
    computer.script_log.unlink()
    (computer.game / "plugins" / "Dt192" / plugin.DESCRIPTION).unlink()
    code, parts, text = computer.check(capsys)
    assert (code, parts["Script.log"], parts["Game plugin"]) == (0, "NOTE", "NOTE")
    assert "click an NPC" in text
    assert "You may need this too: Script.log, Game plugin." in text
    assert "--install-retail-plugin" in text


def test_an_old_plugin(computer, capsys):
    description = computer.game / "plugins" / "Dt192" / plugin.DESCRIPTION
    description.write_text(re.sub(r"<Version>.*?</Version>", "<Version>0.1</Version>", description.read_text()))
    code, parts, text = computer.check(capsys)
    assert (code, parts["Game plugin"]) == (0, "NOTE")
    assert "0.1 is older than" in text


def test_a_user_folder_that_cannot_be_written(computer, capsys, monkeypatch):
    def full(path, content):
        raise OSError("the disk is full")

    monkeypatch.setattr("khazad.app.self_check.save_file", full)
    code, parts, text = computer.check(capsys)
    assert (code, parts) == (1, {"User folder": "FAIL"})
    assert "the disk is full" in text


def test_the_report_has_no_private_details(computer, capsys):
    """Also not in error messages, and not in what packages print."""
    computer.settings.change("PlayerIdentity", {"character_name": "Luthred"})
    secret = Path.home() / "Luthred" / "voice.bin"

    def fail(text):
        print(f"loading {secret}")
        subprocess.run([sys.executable, "-c", f"print({str(secret)!r})"], check=True)
        raise FileNotFoundError(2, "No such file", str(secret))

    computer.voice.before_generate = fail
    code, _, text = computer.check(capsys)
    assert code == 1
    assert text.count("(character)") == 3
    assert "luthred" not in text.lower()
    assert str(Path.home()) not in text


def test_a_command_with_a_name_left_out_is_explained(computer, capsys):
    computer.voice.before_generate = lambda text: sys.exit("run /home/someone/venv/bin/python")
    _, _, text = computer.check(capsys)
    assert "run /home/(user)/venv/bin/python" in text
    assert "Fill it in when you copy a command" in text


def test_a_name_in_a_file_name(computer, capsys):
    computer.settings.change("PlayerIdentity", {"character_name": "Luthred"})
    computer.voice.before_generate = lambda text: sys.exit("Cloning Luthred_1.flac, not Luthredson.flac")
    _, _, text = computer.check(capsys)
    assert "(character)_1.flac, not Luthredson.flac" in text


def test_a_name_in_broken_settings(computer, capsys, monkeypatch):
    """The warning about the broken line quotes it, and after that the name is no longer in the settings."""
    file = computer.settings.config_path
    file.write_text(file.read_text().replace("character_name =", "character_name Luthred"))
    monkeypatch.setattr("khazad.app.self_check.ConfigManager", Restarted(computer.settings))
    _silence(computer)
    _, _, text = computer.check(capsys)
    assert "config.ini is broken" in text
    assert "Luthred" not in text


class Restarted:
    """Reads the settings from disk at the first use, as a new start of the program does."""

    def __init__(self, settings):
        self.settings, self.USER_DATA_DIR, self.started = settings, settings.USER_DATA_DIR, False

    def __call__(self):
        if not self.started:
            self.started = True
            self.settings.__init__()
        return self.settings


def test_a_full_disk_still_gives_a_report(computer, capsys, monkeypatch):
    def full(**how):
        raise OSError("no space left")

    monkeypatch.setattr("khazad.app.self_check.tempfile.TemporaryFile", full)
    _silence(computer)
    code, parts, _ = computer.check(capsys)
    assert (code, set(parts)) == (1, ALL_PARTS)


def test_messages_of_a_progress_bar_and_of_other_programs(computer, capsys, monkeypatch):
    monkeypatch.setattr(self_check.locale, "getpreferredencoding", lambda *_: "cp1252")

    def talk(text):
        print("the real reason")
        print("\r".join(f"{step}%" for step in range(100)))
        sys.stdout.flush()
        sys.stdout.buffer.write("caf\u00e9\n".encode("cp1252"))
        sys.stdout.buffer.flush()
        raise RuntimeError("download failed")

    computer.voice.before_generate = talk
    _, _, text = computer.check(capsys)
    assert "the real reason\n99%\ncaf\u00e9\n" in text


def test_a_group_without_recordings_uses_the_narrator(computer, capsys, tmp_path):
    folder = tmp_path / "own" / "narrator"
    folder.mkdir(parents=True)
    (folder / "me.flac").write_bytes(b"sound")
    (folder / "me.txt").write_text("Hello there")
    computer.settings.change("Paths", {"ref_audio_dir": folder.parent})
    computer.voice.backend_id = "omnivoice"
    code, parts, text = computer.check(capsys, "--device", "gpu")
    assert (code, parts["Voices"]) == (0, "OK"), text


def test_home_folders_as_windows_writes_them(monkeypatch):
    monkeypatch.setattr(self_check.sys, "platform", "win32")
    monkeypatch.setattr(self_check.Path, "home", lambda: r"C:\Users\Jan Smit")
    texts = {
        r"C:\Users\Jan Smit\x": r"%USERPROFILE%\x",
        r"c:/users/jan smit/x": "%USERPROFILE%/x",
        r"No such file: 'C:\\Users\\Jan Smit\\x'": r"No such file: '%USERPROFILE%\\x'",
        r"D:\Jan Smit\Documents\x": r"D:\(user)\Documents\x",
        r"C:\Users\JANSMI~1\x": r"C:\Users\(user)\x",
        r"C:\Games\Jan Smithson\x": r"C:\Games\Jan Smithson\x",
    }
    assert {text: self_check._without_private_details(text) for text in texts} == texts


def test_home_folders_as_linux_writes_them(monkeypatch):
    monkeypatch.setattr(self_check.Path, "home", lambda: "/home/jan")
    wine = "/home/jan/.wine/drive_c/users/jan/Documents"
    assert self_check._without_private_details(wine) == "$HOME/.wine/drive_c/users/(user)/Documents"
    monkeypatch.setattr(self_check.Path, "home", lambda: "/")
    assert self_check._without_private_details("/opt/khazad") == "/opt/khazad"


def test_the_check_is_in_the_menu(computer, capsys, monkeypatch):
    computer.settings.change("Wizard", {"game_mode": "retail"})
    monkeypatch.setattr(sys, "argv", ["main.py"])
    monkeypatch.setattr("builtins.input", lambda prompt="": "10")
    with pytest.raises(SystemExit) as end:
        main.main()
    text = capsys.readouterr().out
    assert end.value.code == 0
    assert "10. Check Khazad" in text
    assert "Everything that Khazad always needs works." in text


def test_the_check_starts_without_any_package():
    """Only the standard library: a missing package must be in the report, not close the program."""
    code = """
import sys
class Nothing:
    def find_spec(self, name, path=None, target=None):
        if name.partition(".")[0] not in sys.stdlib_module_names | {"khazad", "main"}:
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
sys.meta_path.insert(0, Nothing())
import main
sys.argv = ["main.py", "--check", "--device", "cpu"]
main.main()
"""
    result = subprocess.run([sys.executable, "-c", code], cwd=PROJECT_ROOT, capture_output=True, text=True)
    assert result.returncode == 1, result.stderr
    assert "numpy does not load" in result.stdout
    assert "Install Tesseract" not in result.stdout  # That it cannot be tested has another cause
    assert "Traceback" not in result.stdout + result.stderr


def test_all_packages_of_the_project_are_in_the_report():
    text = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    direct = set(re.findall(r'^    "([\w-]+)', text.partition("\ndependencies = [")[2].partition("\n]")[0], re.M))
    engines = {name for packages in self_check.ENGINE_PACKAGES.values() for name in packages.values()}
    reported = {*self_check.PACKAGES.values(), *engines, *self_check.OTHER_PACKAGES}
    assert direct <= reported
