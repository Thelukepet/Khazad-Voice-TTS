"""The shipped templates and distances fit every screen size, until the user calibrates."""

import json

import cv2
import numpy as np
import pytest

from khazad.screen.layout import load_user_config
from khazad.screen.templates import load_user_templates, user_template_files
from khazad.settings.config import ConfigManager
from khazad.settings.files import save_file
from tests.driver import FakeScreen


@pytest.fixture
def screen(monkeypatch):
    """Sets the size of the screen."""

    def resize(width, height):
        FakeScreen(monkeypatch).show(np.zeros((height, width, 3), dtype=np.uint8))

    return resize


@pytest.mark.parametrize(
    "mode, names",
    [
        ("retail", {"start", "end", "corner", "intersect", "icon"}),
        ("echoes", {"left_plant", "right_plant", "tl_corner", "br_corner"}),
    ],
)
def test_shipped_templates_grow_with_the_screen(screen, mode, names):
    screen(2560, 1440)
    normal = load_user_templates(mode)
    screen(5120, 2880)
    double = load_user_templates(mode)

    assert set(normal) == names
    for name in names:
        assert double[name].shape == tuple(2 * side for side in normal[name].shape)


@pytest.mark.parametrize(
    "mode, offsets",
    [
        (
            "retail",
            {"CORNER_OFFSET_X": 22, "CORNER_OFFSET_Y": 20, "PADDING_INTERSECT_X": -20, "PADDING_ICON_Y": 34},
        ),
        (
            "echoes",
            {"body_left_margin": 22, "body_top_margin": 20, "body_right_padding": 0, "body_bottom_padding": 0},
        ),
    ],
)
def test_default_distances_grow_with_the_screen(screen, mode, offsets):
    screen(5120, 2880)
    assert load_user_config(mode) == {"offsets": offsets}


def test_own_templates_are_found_under_a_name_with_accents(screen, monkeypatch, tmp_path):
    """On Windows cv2.imread gives nothing for such a path. This stands for it."""
    monkeypatch.setattr(ConfigManager, "USER_DATA_DIR", tmp_path / "Zoë")
    monkeypatch.setattr(cv2, "imread", lambda *args: None)
    screen(2560, 1440)
    picture = cv2.imencode(".png", np.full((7, 9), 50, np.uint8))[1].tobytes()
    for path in user_template_files("retail").values():
        save_file(path, picture)
    assert {t.shape for t in load_user_templates("retail").values()} == {(7, 9)}

    path.write_bytes(b"")  # A broken one: the shipped templates are used
    assert (7, 9) not in {t.shape for t in load_user_templates("retail").values()}


def test_a_calibrated_layout_is_scaled_to_the_screen(screen, user_folder):
    layout = {"resolution": "2560x1440", "offsets": {"CORNER_OFFSET_X": 8}}
    (user_folder / "layout_retail.json").write_text(json.dumps(layout))

    screen(2560, 1440)
    assert load_user_config("retail")["offsets"] == {"CORNER_OFFSET_X": 8}
    screen(1920, 1080)
    assert load_user_config("retail")["offsets"] == {"CORNER_OFFSET_X": 6}
