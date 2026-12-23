"""The files that players start, in Linux/ and Windows/."""

import os
import re
import shutil
import subprocess
import sys

import pytest

from khazad.app.command_line import get_args
from tests.driver import PROJECT_ROOT

LINUX = PROJECT_ROOT / "Linux"
WINDOWS = PROJECT_ROOT / "Windows"
# Players have shortcuts to these, and the README names them
NAMES = ["calibrate_static", "check", "configure", "install", "start_eoa", "start_lotro", "start_static"]
MODES = [("start_lotro", "retail"), ("start_eoa", "echoes"), ("start_static", "static")]


def test_both_systems_have_the_same_launchers():
    assert sorted(file.stem for file in LINUX.glob("[!_]*.sh")) == NAMES
    assert sorted(file.stem for file in WINDOWS.glob("[!_]*.bat")) == NAMES


@pytest.mark.skipif(not (PROJECT_ROOT / ".git").exists(), reason="needs git")
def test_every_linux_launcher_may_be_started():
    listed = subprocess.run(["git", "ls-files", "-s", "Linux"], cwd=PROJECT_ROOT, capture_output=True, text=True).stdout
    modes = {line.split("\t")[1]: line.split()[0] for line in listed.splitlines()}
    assert {modes[f"Linux/{name}.sh"] for name in NAMES} == {"100755"}


@pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash"), reason="needs Linux")
class TestLinux:
    @pytest.fixture
    def start(self, tmp_path):
        """Runs a launcher in a folder where Python only writes down its arguments."""
        folder = tmp_path / "Luke's games"
        shutil.copytree(LINUX, folder / "Linux")
        python = folder / "venv" / "bin" / "python"
        python.parent.mkdir(parents=True)
        python.write_text('#!/bin/bash\necho "$PWD: $*" >> started.txt\nexit ${RESULT:-0}\n')
        python.chmod(0o755)

        def run(name, *arguments, answers="", result=0):
            done = subprocess.run(
                ["bash", str(folder / "Linux" / f"{name}.sh"), *arguments],
                cwd=tmp_path, input=answers, capture_output=True, text=True,
                env={**os.environ, "RESULT": str(result), "TERM": "dumb"},
            )
            started = folder / "started.txt"
            lines = started.read_text().splitlines() if started.exists() else []
            assert all(line.startswith(f"{folder}: main.py ") for line in lines)
            return done, [line.split(": main.py ")[1] for line in lines]

        run.folder = folder
        return run

    @pytest.mark.parametrize("name, mode", MODES)
    @pytest.mark.parametrize("answer, extra", [("1", ""), ("2", " --voice-mix"), ("", "")])
    def test_a_mode_starts_with_or_without_voice_mix(self, start, name, mode, answer, extra):
        done, started = start(name, answers=f"{answer}\n\n")

        assert started == [f"--mode {mode}{extra}"]
        assert done.returncode == 0 and done.stderr == ""

    @pytest.mark.parametrize("name, arguments", [
        ("calibrate_static", "--calibrate static"), ("configure", "--voice-lab"), ("check", "--check"),
    ])
    def test_the_other_launchers(self, start, name, arguments):
        _, started = start(name, answers="n\n\n")

        assert started == [arguments]

    def test_the_check_passes_its_options_and_result_on(self, start):
        done, started = start("check", "--device", "cpu", result=1)

        assert started == ["--check --device cpu"]
        assert done.returncode == 1

    def test_a_link_to_a_launcher_works(self, start, tmp_path):
        link = tmp_path / "Khazad"
        link.symlink_to(start.folder / "Linux" / "check.sh")

        done = subprocess.run(["bash", str(link)], capture_output=True, text=True)

        assert done.returncode == 0 and done.stderr == ""

    def test_the_window_stays_open_after_an_error(self, start):
        """It closed at once, so nobody could read the error."""
        done, _ = start("start_lotro", answers="1\n", result=5)

        assert "code 5" in done.stdout
        assert done.returncode == 5

    @pytest.mark.parametrize("name", [name for name in NAMES if name != "install"])
    def test_without_an_environment_it_names_the_installer(self, start, name):
        shutil.rmtree(start.folder / "venv")

        done, started = start(name)

        assert "Linux/install.sh" in done.stdout
        assert done.returncode == 1 and started == []


class TestWindows:
    """Batch files cannot run here, so this only reads them."""

    @staticmethod
    def _text(name):
        return (WINDOWS / f"{name}.bat").read_text(encoding="utf-8")

    @pytest.mark.parametrize("name, mode", MODES)
    def test_a_mode_uses_the_shared_file(self, name, mode):
        assert re.search(rf'^call "%~dp0_start\.bat" {mode} ', self._text(name), re.M)

    def test_files_that_are_called_exist(self):
        for file in WINDOWS.glob("*.bat"):
            for called in re.findall(r'call "%~dp0([^"]+)"', file.read_text(encoding="utf-8")):
                assert (WINDOWS / called).is_file(), f"{file.name}: {called}"

    @pytest.mark.parametrize("name", ["_start", "calibrate_static", "check", "configure"])
    def test_the_environment_is_checked_first(self, name):
        text = self._text(name)
        assert 'call "%~dp0_prepare.bat"' in text
        assert text.index("_prepare.bat") < text.index("main.py")

    def test_main_understands_every_argument(self, monkeypatch):
        commands = []
        for file in WINDOWS.glob("*.bat"):
            commands += re.findall(r"main\.py (.+)", file.read_text(encoding="utf-8"))
        assert len(commands) == 4  # A mode, Voice Lab, calibration and the check
        for command in commands:
            arguments = command.replace("%~1", "retail").replace("%VOICE_MIX%", "--voice-mix").replace("%*", "").split()
            monkeypatch.setattr(sys, "argv", ["main.py", *arguments])
            get_args()  # Stops with an error for an unknown argument
