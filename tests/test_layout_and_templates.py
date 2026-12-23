"""The shipped templates and distances at every scale, and the user's own."""

import json

import cv2
import numpy as np
import pytest

from khazad.screen.layout import default_offsets, load_npc_box, own_offsets
from khazad.screen.templates import load_default_templates, load_own_templates, read_picture, user_template_files
from khazad.settings.config import ConfigManager
from khazad.settings.files import save_file


@pytest.mark.parametrize(
    "mode, names",
    [
        ("retail", {"start", "end", "corner", "intersect", "icon"}),
        ("echoes", {"left_plant", "right_plant", "tl_corner", "br_corner"}),
    ],
)
def test_shipped_templates_grow_with_the_scale(mode, names):
    normal = load_default_templates(mode, 1.0)
    double = load_default_templates(mode, 2.0)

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
def test_default_distances_grow_with_the_scale(mode, offsets):
    assert default_offsets(mode, 2.0) == offsets
    # Own templates without a saved layout
    assert own_offsets(mode, 5120) == offsets


def test_pictures_are_read_under_a_name_with_accents(monkeypatch, tmp_path):
    """On Windows cv2.imread gives nothing for such a path. This stands for it."""
    monkeypatch.setattr(ConfigManager, "USER_DATA_DIR", tmp_path / "Zoë")
    monkeypatch.setattr(cv2, "imread", lambda *args: None)
    picture = cv2.imencode(".png", np.full((7, 9), 50, np.uint8))[1].tobytes()
    for path in user_template_files("retail").values():
        save_file(path, picture)
    assert {t.shape for t in load_own_templates("retail").values()} == {(7, 9)}
    assert read_picture(path, colour=True).shape == (7, 9, 3)

    path.write_bytes(b"")  # A broken one: the shipped templates are used
    assert load_own_templates("retail") is None


@pytest.mark.parametrize(
    "resolution, width, offset", [("2560x1440", 2560, 8), ("2560x1440", 1920, 6), ("", 1920, 8), (None, 1920, 8)]
)
def test_a_calibrated_layout_is_scaled_to_the_screenshot(user_folder, resolution, width, offset):
    layout = {"resolution": resolution, "offsets": {"CORNER_OFFSET_X": 8}}
    (user_folder / "layout_retail.json").write_text(json.dumps(layout))

    assert own_offsets("retail", width) == {"CORNER_OFFSET_X": offset}


@pytest.mark.parametrize("box, usable", [([1, 2, 30, 4], True), ([0, 0, 0, 0], False), (None, False), ([1, 2], False)])
def test_the_box_of_the_npc_name(user_folder, box, usable):
    (user_folder / "layout_echoes.json").write_text(json.dumps({"npc_box": box}))
    assert load_npc_box() == (tuple(box) if usable else None)
