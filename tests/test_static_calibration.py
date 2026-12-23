"""Static calibration: draw a box, choose a key, and the choice is saved."""

import numpy as np
import pytest

from khazad.screen import static_calibration


@pytest.fixture
def calibrate(monkeypatch, user_folder, restart):
    """Runs the calibration with a drawn box and an answer to the key question."""

    def run(box, key=""):
        monkeypatch.setattr("PIL.ImageGrab.grab", lambda: np.zeros((90, 160, 3), np.uint8))
        monkeypatch.setattr("khazad.screen.static_calibration.time.sleep", lambda seconds: None)
        for name in ("namedWindow", "setWindowProperty", "destroyWindow"):
            monkeypatch.setattr(f"cv2.{name}", lambda *args: None)
        monkeypatch.setattr("cv2.selectROI", lambda *args, **kwargs: box)
        answers = iter([key] if isinstance(key, str) else key)
        monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
        static_calibration.main()
        return restart().config

    return run


@pytest.mark.parametrize(
    "answer, saved",
    [
        ("", "middle_mouse"),
        ("middle", "middle_mouse"),
        ("F8", "f8"),
        ("t", "t"),
        ("mouse4", "mouse4"),
        # Asked again: not a key, not allowed, and already the stop key
        (["banana", "left", "f12", "f7"], "f7"),
    ],
)
def test_box_and_key_are_saved(calibrate, answer, saved):
    config = calibrate((10, 20, 30, 40), answer)
    settings = config["TTSSettings"]

    box = ["quest_window_box_x", "quest_window_box_y", "quest_window_width", "quest_window_height"]
    assert [settings[name] for name in box] == ["10", "20", "30", "40"]
    assert config["Keys"]["static_read_key"] == saved


def test_no_box_changes_nothing(calibrate):
    settings = calibrate((0, 0, 0, 0))["TTSSettings"]
    assert settings["quest_window_box_x"] == "555"
