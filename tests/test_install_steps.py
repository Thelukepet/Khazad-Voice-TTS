"""The one list of install steps, installer/steps.py, with an imitated command runner."""

import re
import shutil
import subprocess
import sys

import pytest

from tests.driver import PROJECT_ROOT, load_installer_module

graphics = load_installer_module("graphics")
steps = load_installer_module("steps")
versions = load_installer_module("versions")


class Commands:
    """Remembers every command. The ones that contain a text in ``failing`` fail."""

    def __init__(self):
        self.lines = []
        self.failing = []

    def __call__(self, command, cwd):
        line = " ".join(command)
        self.lines.append(line)
        if "-m venv" in line or " venv " in line:
            python = cwd / "venv" / "bin" / "python"
            python.parent.mkdir(parents=True, exist_ok=True)
            python.touch()
        return 1 if any(text in line for text in self.failing) else 0

    def position(self, text):
        return next((i for i, line in enumerate(self.lines) if text in line), None)


@pytest.fixture
def commands():
    return Commands()


@pytest.fixture
def installation(commands, tmp_path, monkeypatch):
    """Returns a function that makes an installation in a temporary folder."""
    monkeypatch.setattr(steps.Path, "home", lambda: tmp_path / "home")
    folder = tmp_path / "Khazad"
    folder.mkdir()

    def make(choice=graphics.CPU, platform="linux", **options):
        return steps.Installation(folder, choice, run=commands, platform=platform, **options)

    return make


def test_everything_goes_right(installation, commands):
    assert installation(choice=2).install() == steps.READY

    order = ["-m venv", "torch==2.12.0+cu126", "requirements.txt", "split_sentences", "--check --device gpu"]
    places = [commands.position(text) for text in order]
    assert None not in places and places == sorted(places)


@pytest.mark.parametrize("command", ["-m venv", "ensurepip", "torch==", "requirements.txt"])
def test_a_required_step_that_fails_stops_the_installation(installation, commands, capsys, command):
    commands.failing = [command]

    assert installation().install() == steps.FAILED

    assert command in commands.lines[-1]
    text = capsys.readouterr().out
    assert re.search(r"\[ERROR\] The installation failed at step \d: .+\nThis command failed with code 1: .+\n.+", text)


@pytest.mark.parametrize("command", ["uninstall", "split_sentences", "--no-deps -e", "install --upgrade pip"])
def test_a_step_that_khazad_can_do_without_does_not_stop_it(installation, commands, command):
    commands.failing = [command]

    assert installation().install() == steps.READY


def test_the_check_decides_the_result(installation, commands):
    commands.failing = ["--check"]

    assert installation().install() == steps.NOT_READY


def test_complete_is_only_said_after_a_good_check(capsys):
    steps.report(steps.READY)
    assert "INSTALLATION COMPLETE" in capsys.readouterr().out

    steps.report(steps.NOT_READY)
    text = capsys.readouterr().out
    assert "COMPLETE" not in text and "NOT READY" in text

    steps.report(steps.FAILED)
    assert "COMPLETE" not in capsys.readouterr().out


def test_with_uv_no_pip_is_needed(installation, commands):
    installation(uv="/tools/uv").install()

    assert commands.position("/tools/uv venv") is not None
    assert not [line for line in commands.lines if "-m pip" in line or "ensurepip" in line]


def test_a_working_environment_is_kept(installation, commands):
    first = installation()
    first.install()
    marker = first.venv / "marker"
    marker.touch()
    commands.lines.clear()

    installation().install()

    assert marker.exists() and commands.position("-m venv") is None


@pytest.mark.parametrize("fresh, broken", [(True, False), (False, True)])
def test_an_environment_is_made_again(installation, commands, fresh, broken):
    """Broken, or made with a version of Python that does not work."""
    first = installation()
    first.install()
    marker = first.venv / "marker"
    marker.touch()
    commands.failing = ["sys.version_info"] if broken else []

    assert installation(fresh=fresh).install() == steps.READY

    assert not marker.exists()


def test_an_environment_that_is_in_use_gives_a_message(installation, commands, capsys, monkeypatch):
    installation().install()

    def locked(folder):
        raise PermissionError("in use")

    monkeypatch.setattr(steps.shutil, "rmtree", locked)

    assert installation(fresh=True).install() == steps.FAILED
    assert "in use" in capsys.readouterr().out


@pytest.mark.parametrize("version, bits_64", [((3, 13, 1), True), ((3, 9, 0), True), ((3, 12, 0), False)])
def test_a_wrong_python_is_refused_with_an_explanation(version, bits_64):
    with pytest.raises(steps.InstallError, match=r"Khazad needs Python 3\.12 \(64-bit\)"):
        steps.check_python(version, bits_64)


@pytest.mark.parametrize("version", [(3, 10, 0), (3, 11, 9), (3, 12, 4)])
def test_a_right_python_is_accepted(version):
    steps.check_python(version, True)


def test_the_python_versions_are_those_of_the_project():
    text = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    oldest, too_new = re.search(r'requires-python = ">=3\.(\d+),<3\.(\d+)"', text).groups()

    assert steps.OLDEST_PYTHON == (3, int(oldest)) and steps.NEWEST_PYTHON == (3, int(too_new) - 1)


def test_nothing_is_installed_with_a_wrong_python(monkeypatch, capsys):
    monkeypatch.setattr(steps, "NEWEST_PYTHON", (3, 1))
    monkeypatch.setattr(steps.Installation, "install", lambda self: pytest.fail("installed"))

    assert steps.main(["--graphics", "4"]) == steps.FAILED
    assert "[ERROR] This is Python" in capsys.readouterr().out


def test_a_program_that_does_not_exist_is_a_failed_command(tmp_path):
    assert steps.run_command(["no-such-program"], tmp_path) == 1
    assert steps.run_command([sys.executable, "-c", "raise SystemExit(5)"], tmp_path) == 5


# --- Questions ---


@pytest.mark.parametrize("answers, choice", [([""], 2), (["3"], 3), (["7", "x", "4"], 4)])
def test_the_question_is_repeated_until_the_answer_is_a_choice(answers, choice):
    assert steps.ask_choice(2, None, ask=lambda text: answers.pop(0)) == choice
    assert not answers


def test_without_anybody_to_answer_the_suggestion_is_taken():
    def nobody(text):
        raise EOFError

    assert steps.ask_choice(1, None, ask=nobody) == 1


@pytest.mark.parametrize("earlier, expected", [(4, 4), (None, 2)])
def test_an_update_keeps_the_earlier_choice(monkeypatch, earlier, expected):
    """Also when there is a graphics card that fits something else."""
    chosen = []
    monkeypatch.setattr(steps.graphics, "installed_choice", lambda folder: earlier)
    monkeypatch.setattr(steps.graphics, "find_card", lambda: graphics.Card("NVIDIA GeForce RTX 4070", "566.03"))
    monkeypatch.setattr(steps.Installation, "install", lambda self: chosen.append(self.choice) or steps.READY)

    assert steps.main(["--no-questions"]) == steps.READY
    assert chosen == [expected]


@pytest.mark.parametrize(
    "name, driver, choice",
    [
        ("NVIDIA GeForce RTX 5070 Ti", "572.16", 3),
        ("NVIDIA RTX PRO 6000 Blackwell Workstation Edition", "573.44", 3),
        ("NVIDIA GeForce RTX 4050 Laptop GPU", "576.02", 2),
        ("NVIDIA GeForce GTX 1070", "576.02", 2),  # torch for CUDA 12.8 no longer supports it
        ("NVIDIA GeForce GTX 1070", "546.12", 1),
        ("NVIDIA GeForce RTX 3080", "", 1),
        ("NVIDIA Quadro RTX 5000", "576.02", 2),
    ],
)
def test_the_suggestion_fits_the_card(name, driver, choice):
    assert graphics.suggest(graphics.Card(name, driver)) == choice


def test_without_a_card_the_cpu_is_suggested():
    assert graphics.suggest(None) == graphics.CPU


def test_the_card_is_found_with_nvidia_smi_or_with_windows_itself(monkeypatch):
    monkeypatch.setattr(graphics, "_ask", lambda command: "NVIDIA GeForce RTX 4070, 566.03\n" if "smi" in command[0] else "")
    assert graphics.find_card() == ("NVIDIA GeForce RTX 4070", "566.03")

    windows = "Node,Name\n\nPC,Intel(R) UHD Graphics 630\nPC,NVIDIA GeForce GTX 1070"
    monkeypatch.setattr(graphics, "_ask", lambda command: windows if command[0] == "wmic" else "")
    assert graphics.find_card() == ("NVIDIA GeForce GTX 1070", "")

    monkeypatch.setattr(graphics, "_ask", lambda command: "")
    assert graphics.find_card() is None


@pytest.mark.parametrize("packages", ["Lib/site-packages", "lib/python3.12/site-packages"])
@pytest.mark.parametrize("version, choice", [("2.5.1+cu121", 1), ("2.12.0+cpu", 4), ("2.16.0", None)])
def test_the_earlier_choice_is_read_from_torch(tmp_path, packages, version, choice):
    (tmp_path / "venv" / packages / f"torch-{version}.dist-info").mkdir(parents=True)

    assert graphics.installed_choice(tmp_path) == choice


def test_every_choice_has_its_own_torch():
    assert versions.TORCH.keys() == graphics.CHOICES.keys()
    assert {build.folder for build in versions.TORCH.values()} == {"cu121", "cu126", "cu128", "cpu"}


# --- Shortcuts ---


def test_the_linux_menu_gets_three_entries_that_point_to_real_files(tmp_path):
    steps.write_desktop_files(PROJECT_ROOT, tmp_path / "new" / "applications")

    files = sorted((tmp_path / "new" / "applications").iterdir())
    assert [file.stem for file in files] == [
        "Khazad Voice TTS (EOA)", "Khazad Voice TTS (LOTRO)", "Khazad Voice TTS Configuration Suite",
    ]
    for file in files:
        text = file.read_text(encoding="utf-8")
        assert steps.Path(re.search(r'^Exec="(.+)"$', text, re.M)[1]).is_file()
        assert steps.Path(re.search(r"^Icon=(.+)$", text, re.M)[1]).is_file()


def test_the_windows_desktop_gets_four_shortcuts(tmp_path):
    folder = tmp_path / "Luke's games"
    folder.mkdir()
    text = steps.windows_shortcuts(folder, folder / "python.exe")

    assert text.count("$link.Save()") == 4
    assert "'main.py --voice-lab'" in text
    assert "Luke''s games" in text  # How PowerShell writes a quote mark
    assert "IconLocation" not in text
    (folder / "logo.ico").touch()
    assert steps.windows_shortcuts(folder, folder / "python.exe").count("IconLocation") == 4


def test_windows_commands_use_the_windows_folders(installation, commands, monkeypatch):
    monkeypatch.setattr(steps.shutil, "which", lambda name: None)

    installation(platform="win32").install()

    assert commands.position("winget install") is not None
    assert commands.position("powershell") is not None
    assert "triton" not in " ".join(commands.lines)


# --- The scripts that players start ---


@pytest.mark.parametrize("name", ["Linux/install.sh", "Windows/install.bat"])
def test_the_scripts_only_look_for_python(name):
    text = (PROJECT_ROOT / name).read_text(encoding="utf-8").replace("\\", "/")

    assert "installer/steps.py" in text
    assert "pip install" not in text and "git" not in text.lower()


@pytest.mark.parametrize("name", ["Linux/configure.sh", "Windows/configure.bat"])
def test_voice_lab_starts_without_pip(name):
    text = (PROJECT_ROOT / name).read_text(encoding="utf-8")

    assert "main.py --voice-lab" in text
    assert not re.search(r"\bpip\b", text)


def test_batch_files_have_no_loose_ampersand_in_the_title():
    """The part behind it would run as a command (issue 42)."""
    for file in (PROJECT_ROOT / "Windows").glob("*.bat"):
        for line in file.read_text(encoding="utf-8").splitlines():
            assert not (line.lower().startswith("title") and "&" in line), file.name


def test_batch_files_only_jump_to_labels_that_exist():
    for file in (PROJECT_ROOT / "Windows").glob("*.bat"):
        text = file.read_text(encoding="utf-8")
        labels = set(re.findall(r"^:(\w+)", text, re.M))
        assert set(re.findall(r"goto :(\w+)", text)) <= labels, file.name


@pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash"), reason="needs Linux")
class TestInstallScript:
    @pytest.fixture
    def script(self, tmp_path):
        """Runs install.sh with a steps.py that only shows its arguments."""
        (tmp_path / "Linux").mkdir()
        (tmp_path / "installer").mkdir()
        shutil.copy(PROJECT_ROOT / "Linux" / "install.sh", tmp_path / "Linux")
        (tmp_path / "installer" / "steps.py").write_text("import sys\nprint('STEPS', sys.argv[1:])\nsys.exit(3)\n")

        def run(*arguments):
            command = ["bash", "Linux/install.sh", *arguments]
            return subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, stdin=subprocess.DEVNULL)

        return run

    def test_a_chosen_python_is_used_and_the_result_is_passed_on(self, script):
        result = script("--python-bin", sys.executable, "--graphics", "4")

        assert f"Using Python: {sys.executable}" in result.stdout
        assert "STEPS ['--graphics', '4']" in result.stdout
        assert result.returncode == 3

    @pytest.mark.parametrize("arguments", [["--python-bin"], ["--python-bin", "/no/such/python"]])
    def test_a_python_that_is_not_there_gives_a_message(self, script, arguments):
        result = script(*arguments)

        assert "[ERROR]" in result.stdout and "STEPS" not in result.stdout
        assert result.returncode == 1
