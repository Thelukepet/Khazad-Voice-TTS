"""Tests for the first-run wizard."""

import sys
import types
import pytest
from unittest.mock import MagicMock, patch

from khazad.app.wizard import (
    _ask,
    _device_choice,
    _game_mode_choice,
    _identity_choice,
    ensure_player_identity,
)
from khazad.settings.config import ConfigManager


@pytest.fixture(autouse=True)
def no_graphics_card(monkeypatch):
    """The wizard asks torch for a graphics card. Loading the real one takes seconds."""
    torch = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False))
    monkeypatch.setitem(sys.modules, "torch", torch)


class TestAskHelper:
    def test_default_on_empty_input(self):
        with patch("builtins.input", return_value=""):
            assert _ask("Go? [Y/n]: ", choices=["y", "n"], default="y") == "y"

    def test_numeric_alias_selects_choice(self):
        with patch("builtins.input", return_value="2"):
            assert _ask("Pick: ", choices=["retail", "echoes"]) == "echoes"

    def test_case_insensitive(self):
        with patch("builtins.input", return_value="Y"):
            assert _ask("Go? ", choices=["y", "n"]) == "y"

    def test_reasks_on_invalid(self):
        answers = iter(["banana", "1"])
        with patch("builtins.input", side_effect=lambda _: next(answers)):
            assert _ask("Pick: ", choices=["retail", "echoes"]) == "retail"


class TestDeviceChoice:
    def test_gpu_detected_defaults_gpu(self):
        with patch("khazad.app.wizard._detect_gpu", return_value=True), patch(
            "builtins.input", return_value=""
        ):
            assert _device_choice() == "gpu"

    def test_no_gpu_forces_cpu(self):
        with patch("khazad.app.wizard._detect_gpu", return_value=False), patch(
            "builtins.input", return_value=""
        ):
            assert _device_choice() == "cpu"

    def test_gpu_user_declines_cpu(self):
        with patch("khazad.app.wizard._detect_gpu", return_value=True), patch(
            "builtins.input", return_value="n"
        ):
            assert _device_choice() == "cpu"

    def test_suggests_the_last_choice(self):
        with patch("khazad.app.wizard._detect_gpu", return_value=True):
            for answer, device in [("n", "cpu"), ("", "cpu"), ("y", "gpu"), ("", "gpu")]:
                with patch("builtins.input", return_value=answer):
                    assert _device_choice() == device

    def test_a_card_that_was_not_found_is_not_a_choice(self):
        with patch("builtins.input", return_value=""):
            with patch("khazad.app.wizard._detect_gpu", return_value=False):
                assert _device_choice() == "cpu"
            with patch("khazad.app.wizard._detect_gpu", return_value=True):
                assert _device_choice() == "gpu"


class TestGameModeChoice:
    def test_default_retail(self):
        with patch("builtins.input", return_value=""):
            assert _game_mode_choice() == "retail"

    def test_echoes(self):
        with patch("builtins.input", return_value="2"):
            assert _game_mode_choice() == "echoes"


class TestWizardFlow:
    def test_maybe_run_wizard_first_run(self):
        """No stored game mode -> wizard launches."""
        from khazad.app import wizard as wz

        cfg = MagicMock()
        cfg.config = MagicMock()
        cfg.config.get.return_value = None  # no stored mode

        with patch("khazad.app.wizard.ConfigManager", return_value=cfg), patch(
            "khazad.app.wizard.run_wizard"
        ) as rw, patch("sys.argv", ["khazad"]):
            assert wz.maybe_run_wizard() is True
            rw.assert_called_once()

    def test_maybe_run_wizard_skips_when_configured(self):
        """Stored game mode and no --setup -> wizard skipped."""
        from khazad.app import wizard as wz

        cfg = MagicMock()
        cfg.config = MagicMock()
        cfg.config.get.return_value = "retail"

        with patch("khazad.app.wizard.ConfigManager", return_value=cfg), patch(
            "sys.argv", ["khazad"]
        ):
            assert wz.maybe_run_wizard() is False

    def test_setup_flag_forces_wizard(self):
        from khazad.app import wizard as wz

        cfg = MagicMock()
        cfg.config = MagicMock()
        cfg.config.get.return_value = "retail"

        with patch("khazad.app.wizard.ConfigManager", return_value=cfg), patch(
            "khazad.app.wizard.run_wizard"
        ) as rw, patch("sys.argv", ["khazad", "--setup"]):
            assert wz.maybe_run_wizard() is True
            rw.assert_called_once()


class TestIdentityChoice:
    def test_prompts_and_stores(self):
        cfg = ConfigManager()
        answers = iter(["Luke", "2", "3", "2"])  # name, Elf, Hunter, Female

        with patch(
            "builtins.input", side_effect=lambda _: next(answers)
        ):
            _identity_choice()

        assert cfg.get_str("PlayerIdentity", "character_name") == "Luke"
        assert cfg.get_str("PlayerIdentity", "character_race") == "Elf"
        assert cfg.get_str("PlayerIdentity", "character_class") == "Hunter"
        assert cfg.get_str("PlayerIdentity", "character_gender") == "Female"

    @pytest.mark.parametrize("answer, gender", [("", "Female"), ("1", "Male"), ("3", "")])
    def test_gender_is_optional_and_can_be_changed(self, answer, gender):
        cfg = ConfigManager()
        cfg.change("PlayerIdentity", {"character_name": "Luke", "character_gender": "Female"})
        answers = iter(["", "", "", answer])
        with patch("builtins.input", side_effect=lambda _: next(answers)):
            _identity_choice()
        assert cfg.get_str("PlayerIdentity", "character_gender") == gender

    def test_existing_values_are_defaults(self):
        """Re-running the wizard keeps stored values on Enter."""
        cfg = ConfigManager()
        cfg.change(
            "PlayerIdentity",
            {"character_name": "Luke", "character_race": "Elf", "character_class": "Hunter"},
        )

        with patch(
            "builtins.input", side_effect=lambda _: ""
        ):
            _identity_choice()

        assert cfg.get_str("PlayerIdentity", "character_name") == "Luke"
        assert cfg.get_str("PlayerIdentity", "character_race") == "Elf"
        assert cfg.get_str("PlayerIdentity", "character_class") == "Hunter"

    def test_empty_name_reasks(self):
        cfg = ConfigManager()
        answers = iter(["", "Luke", "1", "1", ""])

        with patch(
            "builtins.input", side_effect=lambda _: next(answers)
        ):
            _identity_choice()

        assert cfg.get_str("PlayerIdentity", "character_name") == "Luke"


class TestEnsurePlayerIdentity:
    def test_skips_when_name_configured(self):
        cfg = ConfigManager()
        cfg.change("PlayerIdentity", {"character_name": "Luke"})

        with patch(
            "khazad.app.wizard._identity_choice"
        ) as ic:
            ensure_player_identity()
            ic.assert_not_called()

    def test_prompts_when_name_missing(self):
        with patch(
            "khazad.app.wizard._identity_choice"
        ) as ic:
            ensure_player_identity()
            ic.assert_called_once()

    def test_never_raises_on_config_error(self):
        with patch(
            "khazad.app.wizard.ConfigManager", side_effect=RuntimeError("boom")
        ):
            ensure_player_identity()  # must not raise
