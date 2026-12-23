"""What each argument and each menu choice starts."""

import sys
import types
from pathlib import Path

import pytest

import main


@pytest.fixture
def started(monkeypatch, restart):
    """Records what the program would start, as a user who finished the setup wizard."""
    settings = restart()
    settings.config.add_section("Wizard")
    settings.config.set("Wizard", "game_mode", "retail")
    settings.config.set("PlayerIdentity", "character_name", "Luthred")

    started = []
    monkeypatch.setattr(
        "khazad.app.command_line.start_mode",
        lambda mode, device, voice_mix=False: started.append((mode, device, voice_mix)),
    )
    monkeypatch.setattr(
        "khazad.screen.static_calibration.main", lambda: started.append("static calibration")
    )
    monkeypatch.setattr("khazad.app.wizard.run_wizard", lambda: started.append("wizard"))
    lab = types.ModuleType("khazad.lab.ui")
    lab.create_ui = lambda: types.SimpleNamespace(
        launch=lambda inbrowser, allowed_paths: started.append(f"voice lab, browser={inbrowser}")
    )
    monkeypatch.setitem(sys.modules, "khazad.lab.ui", lab)
    return started


def run(monkeypatch, *arguments, answers=()):
    """Run the program. ``answers`` are what the user types, in order."""
    waiting = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(waiting))
    monkeypatch.setattr(sys, "argv", ["main.py", *arguments])
    main.main()
    assert list(waiting) == [], "The program asked fewer questions than expected"


@pytest.mark.parametrize(
    "arguments, expected",
    [
        (["--mode", "retail", "--device", "cpu"], ("retail", "cpu", False)),
        (["--mode", "echoes", "--device", "gpu"], ("echoes", "gpu", False)),
        (["--mode", "static", "--device", "cpu"], ("static", "cpu", False)),
        (["--mode", "retail", "--device", "cpu", "--voice-mix"], ("retail", "cpu", True)),
        (["--calibrate", "static"], "static calibration"),
        (["--voice-lab"], "voice lab, browser=True"),
        (["--setup"], "wizard"),
    ],
)
def test_arguments(started, monkeypatch, arguments, expected):
    run(monkeypatch, *arguments)
    assert started == [expected]


@pytest.mark.parametrize("answer, device", [("1", "cpu"), ("2", "gpu"), ("", "cpu")])
def test_the_audio_engine_is_asked_when_it_is_not_given(started, monkeypatch, answer, device):
    run(monkeypatch, "--mode", "retail", answers=[answer])
    assert started == [("retail", device, False)]


def test_the_audio_engine_question_suggests_the_last_choice(started, monkeypatch, restart, capsys):
    run(monkeypatch, "--mode", "retail", answers=["2"])
    restart().config.set("PlayerIdentity", "character_name", "Luthred")
    run(monkeypatch, "--mode", "echoes", answers=[""])
    assert started == [("retail", "gpu", False), ("echoes", "gpu", False)]
    assert "2. GPU (OmniVoice) [Last choice]" in capsys.readouterr().out
    run(monkeypatch, "--mode", "retail", answers=["1"])
    run(monkeypatch, "--mode", "retail", answers=[""])
    assert [device for _, device, _ in started[2:]] == ["cpu", "cpu"]


def test_an_engine_given_as_argument_is_not_a_new_choice(started, monkeypatch):
    run(monkeypatch, "--mode", "retail", answers=["2"])
    run(monkeypatch, "--mode", "retail", "--device", "cpu")
    run(monkeypatch, "--mode", "retail", answers=[""])
    assert [device for _, device, _ in started] == ["gpu", "cpu", "gpu"]


@pytest.mark.parametrize(
    "arguments", [["--mode", "bree"], ["--device", "tpu"], ["--calibrate", "retail"]]
)
def test_unknown_values_are_refused(started, monkeypatch, arguments):
    with pytest.raises(SystemExit):
        run(monkeypatch, *arguments)
    assert started == []


@pytest.mark.parametrize(
    "choice, more_answers, expected",
    [
        ("1", ["1"], ("retail", "cpu", False)),
        ("2", ["2"], ("echoes", "gpu", False)),
        ("3", ["1"], ("static", "cpu", False)),
        ("4", [], "static calibration"),
        ("5", [], "voice lab, browser=True"),
        ("7", ["1"], ("retail", "cpu", True)),
        ("8", ["1"], ("echoes", "cpu", True)),
        ("9", ["1"], ("static", "cpu", True)),
    ],
)
def test_menu(started, monkeypatch, choice, more_answers, expected):
    run(monkeypatch, answers=[choice, *more_answers])
    assert started == [expected]


def test_an_unknown_menu_choice_starts_nothing(started, monkeypatch, capsys):
    run(monkeypatch, answers=["42"])
    assert started == []
    assert "Invalid choice: 42" in capsys.readouterr().out


def test_the_first_start_without_arguments_opens_the_wizard(started, monkeypatch, restart):
    restart().config.remove_section("Wizard")
    run(monkeypatch)
    assert started == ["wizard"]


def test_the_first_start_with_a_mode_skips_the_wizard(started, monkeypatch, restart):
    restart().config.remove_section("Wizard")
    # Name, race and class are asked when they are unknown. Enter skips them.
    asked = []
    monkeypatch.setattr("khazad.app.wizard._identity_choice", lambda: asked.append("identity"))
    run(monkeypatch, "--mode", "retail", "--device", "cpu")
    assert started == [("retail", "cpu", False)]
    assert asked == ["identity"]


@pytest.mark.parametrize("how", ["argument", "menu"])
def test_install_the_game_plugin(started, monkeypatch, how):
    plugins = Path.home() / "Documents" / "The Lord of the Rings Online" / "plugins"
    # The maker of the plugin has more plugins, and they share this folder
    other_file = plugins / "Dt192" / "Other.plugin"
    other_file.parent.mkdir(parents=True, exist_ok=True)
    other_file.write_text("another plugin")
    (plugins / "Other").mkdir(exist_ok=True)

    if how == "argument":
        run(monkeypatch, "--install-retail-plugin")
    else:
        run(monkeypatch, answers=["6"])

    assert (plugins / "Dt192" / "getNPCName.plugin").exists()
    assert (plugins / "Dt192" / "getNPCName" / "Main.lua").exists()
    assert other_file.exists()
    assert (plugins / "Other").exists()
