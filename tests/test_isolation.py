"""The tests must never touch the settings, calibration or voice memory of the person running them."""

import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import REAL_HOME, TEST_HOME
from tests.driver import PROJECT_ROOT


def test_every_user_path_is_in_the_test_home():
    from khazad.screen.layout import get_layout_file
    from khazad.settings.config import ConfigManager
    from khazad.voices.memory import get_memory_file_path

    paths = [
        ConfigManager.USER_DATA_DIR,
        ConfigManager().config_path,
        get_layout_file("retail"),
        get_layout_file("echoes"),
        get_memory_file_path("retail", "omnivoice"),
    ]

    for path in paths:
        assert TEST_HOME in Path(path).parents
        assert REAL_HOME / ".khazad-voice-tts" not in [path, *Path(path).parents]


def test_a_program_started_by_a_test_uses_the_test_home():
    code = "from khazad.settings.config import ConfigManager as C; print(C.USER_DATA_DIR)"

    result = subprocess.run(
        [sys.executable, "-c", code], cwd=PROJECT_ROOT, capture_output=True, text=True
    )

    assert result.stdout.strip() == str(TEST_HOME / ".khazad-voice-tts")


@pytest.mark.parametrize("turn", [1, 2])
def test_settings_of_one_test_do_not_reach_the_next(user_folder, restart, turn):
    assert [p.name for p in user_folder.iterdir()] == ["config.ini"]
    settings = restart()
    assert settings.get_str("PlayerIdentity", "character_name") == ""

    settings.config.set("PlayerIdentity", "character_name", "Luthred")
    settings.device = "cpu"  # Saves the file
