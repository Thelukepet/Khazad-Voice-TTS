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
        monkeypatch.setattr("builtins.input", lambda prompt="": key)
        static_calibration.main()
        return restart().config["TTSSettings"]

    return run


@pytest.mark.parametrize(
    "answer, saved",
    [("", "middle_mouse"), ("middle", "middle_mouse"), ("F8", "f8"), ("t", "t")],
)
def test_box_and_key_are_saved(calibrate, answer, saved):
    settings = calibrate((10, 20, 30, 40), answer)

    box = ["quest_window_box_x", "quest_window_box_y", "quest_window_width", "quest_window_height"]
    assert [settings[name] for name in box] == ["10", "20", "30", "40"]
    assert settings["quest_window_mode"] == "static"
    assert settings["quest_trigger_key"] == saved


def test_no_box_changes_nothing(calibrate):
    settings = calibrate((0, 0, 0, 0))
    assert settings["quest_window_mode"] == "auto"
    assert settings["quest_window_box_x"] == "555"
