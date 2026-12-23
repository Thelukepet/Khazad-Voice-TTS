"""The quest window is found on a screen of any size, and the size that worked is remembered."""

import json
from dataclasses import dataclass

import cv2
import numpy as np
import pytest

from khazad.reading.reader import Reader
from khazad.screen import scales
from khazad.screen.calibration import auto_calibrate
from khazad.screen.echoes import extract_echoes_areas
from khazad.screen.retail import extract_quest_areas
from khazad.screen.templates import user_template_files
from tests.driver import ECHOES_SHOTS, LHAN_GARAN, LHAN_GARAN_TEXT, RETAIL_SHOTS, Button, click, needs_tesseract, wait_until

ECHOES = ECHOES_SHOTS / "lotroclient 2026-10-15 20-05-21.png"


def on_screen(image, width, height):
    """The game keeps the size of its windows, so a larger screen only adds space around them."""
    high, wide = height - image.shape[0], width - image.shape[1]
    sides = high // 2, high - high // 2, wide // 2, wide - wide // 2
    return cv2.copyMakeBorder(image, *sides, cv2.BORDER_CONSTANT, value=(40, 50, 45))


def drawn(image, scale):
    method = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    return cv2.resize(image, None, fx=scale, fy=scale, interpolation=method)


@pytest.fixture(scope="module")
def retail():
    return cv2.imread(str(LHAN_GARAN))


@pytest.fixture(scope="module")
def larger(retail):
    """A size of the interface that nothing but the search finds."""
    return on_screen(drawn(retail, 1.2), 3840, 2160)


@pytest.fixture
def searches(monkeypatch):
    """The searches that were done."""
    done = []
    real = scales._likely_scales
    monkeypatch.setattr(scales, "_likely_scales", lambda *args: done.append(args) or real(*args))
    return done


def remembered(user_folder):
    file = user_folder / "screen_scales.json"
    return json.loads(file.read_text()) if file.exists() else {}


@needs_tesseract
@pytest.mark.parametrize("size", [(3440, 1440), (3840, 2160)])
def test_a_larger_screen_needs_no_search(database, retail, searches, user_folder, size):
    reading = Reader(database, "retail").read(on_screen(retail, *size))

    assert reading.text == LHAN_GARAN_TEXT
    assert not searches
    assert remembered(user_folder) == {"retail": {f"{size[0]}x{size[1]}": 1.0}}


@needs_tesseract
def test_another_interface_size_is_searched_once(database, larger, searches, user_folder):
    assert Reader(database, "retail").read(larger).text == LHAN_GARAN_TEXT
    assert remembered(user_folder)["retail"]["3840x2160"] == pytest.approx(1.2, abs=0.06)

    assert extract_quest_areas(larger, search=False)[1] is not None
    assert len(searches) == 1


def test_without_search_an_unknown_size_is_not_found(larger, searches, user_folder):
    assert extract_quest_areas(larger, search=False) == (None, None)
    assert not searches
    assert remembered(user_folder) == {}


def test_the_normal_size_is_not_written_down(retail, user_folder):
    assert extract_quest_areas(retail)[1] is not None
    assert remembered(user_folder) == {}


@pytest.mark.parametrize("content", ["{broken", '{"retail": 3}', '{"retail": {"3440x1440": "big"}}', '{"retail": {"3440x1440": -1}}'])
def test_a_broken_memory_is_ignored(retail, user_folder, content):
    (user_folder / "screen_scales.json").write_text(content)
    assert extract_quest_areas(on_screen(retail, 3440, 1440))[1] is not None
    assert remembered(user_folder) == {"retail": {"3440x1440": 1.0}}


def test_a_window_that_cannot_be_remembered_is_still_read(retail, monkeypatch):
    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(scales, "save_json", fail)
    assert extract_quest_areas(on_screen(retail, 3440, 1440))[1] is not None


@dataclass
class Find:
    scale: float
    score: float


def test_a_doubtful_find_does_not_hide_a_better_one(user_folder):
    """With a low sensitivity setting, a wrong scale can seem to fit."""
    scores = {3440 / 2560: 0.45, 1.0: 0.9}
    found = scales.try_scales("retail", np.zeros((1440, 3440), np.uint8), lambda s: Find(s, scores[s]))
    assert found.scale == 1.0
    assert remembered(user_folder) == {"retail": {"3440x1440": 1.0}}


def test_a_doubtful_find_counts_after_a_search(monkeypatch, user_folder):
    """Such as with another UI skin, where nothing fits well. It is searched once."""
    looks = []
    monkeypatch.setattr(scales, "_likely_scales", lambda *args: looks.append(args) or [1.2, 1.25])
    scores = {1.0: 0.4, 1.2: 0.6, 1.25: 0.5}
    gray = np.zeros((1440, 2560), np.uint8)

    def look(search):
        return scales.try_scales("retail", gray, lambda s: Find(s, scores[s]), search)

    assert look(search=False) is None
    assert look(search=True).scale == 1.2
    assert look(search=False).scale == 1.2
    assert len(looks) == 1


def test_a_low_sensitivity_does_not_give_a_wrong_window(larger, restart):
    normal = extract_quest_areas(larger)[1]
    restart().config.set("Detection", "template_threshold", "0.3")
    (scales._remembered_file()).unlink()

    assert extract_quest_areas(larger, search=False) == (None, None)
    assert np.abs(np.subtract(extract_quest_areas(larger)[1].size, normal.size)).max() <= 6


def test_a_memory_that_cannot_be_opened_is_ignored(retail, user_folder):
    (user_folder / "screen_scales.json").mkdir()
    assert extract_quest_areas(on_screen(retail, 3440, 1440))[1] is not None


def test_a_wrong_memory_is_replaced(retail, user_folder):
    (user_folder / "screen_scales.json").write_text('{"retail": {"3440x1440": 1.6}}')
    assert extract_quest_areas(on_screen(retail, 3440, 1440))[1] is not None
    assert remembered(user_folder) == {"retail": {"3440x1440": 1.0}}


@pytest.mark.parametrize("name", ["2026-10-11 193957", "2026-10-11 194048", "2026-10-11 194101"])
def test_the_corner_on_the_right_side_is_not_taken_for_the_real_one(name):
    """At this size the right one fits a little better."""
    image = cv2.imread(str(RETAIL_SHOTS / f"Screenshot {name}.png"))
    image = cv2.resize(image, (1920, 1080), interpolation=cv2.INTER_AREA)
    title, text = extract_quest_areas(image, search=False)
    assert title and text and text.width > 200
    assert auto_calibrate(image, "retail")[0]


# --- Calibration ---


@pytest.mark.parametrize("mode, extract", [("retail", extract_quest_areas), ("echoes", extract_echoes_areas)])
def test_calibration_works_on_an_ultrawide_screen(monkeypatch, user_folder, mode, extract):
    image = on_screen(cv2.imread(str(LHAN_GARAN if mode == "retail" else ECHOES)), 3440, 1440)
    before = [np.array(part) for part in extract(image)]

    ok, report = auto_calibrate(image, mode)

    assert ok, report["message"]
    # From now on the own templates are enough
    monkeypatch.setattr("khazad.screen.finding.try_scales", None)
    after = extract(image)
    text = 1 if mode == "retail" else 0
    assert np.abs(np.subtract(np.array(after[text]).shape, before[text].shape)).max() <= 6


def test_when_the_own_templates_do_not_fit_the_shipped_ones_are_used(retail):
    noise = np.random.default_rng(1)
    for path in user_template_files("retail").values():
        path.parent.mkdir(exist_ok=True)
        cv2.imwrite(str(path), noise.integers(0, 255, (20, 20), np.uint8))
    assert extract_quest_areas(retail)[1] is not None


# --- Echoes ---


def test_echoes_is_found_on_an_ultrawide_screen(user_folder):
    assert extract_echoes_areas(on_screen(cv2.imread(str(ECHOES)), 3440, 1440))[0] is not None
    assert remembered(user_folder) == {"echoes": {"3440x1440": 1.0}}


def test_echoes_uses_the_sensitivity_setting(restart):
    restart().config.set("Detection", "template_threshold", "1.01")
    assert extract_echoes_areas(cv2.imread(str(ECHOES))) == (None, None, None)


def test_a_name_box_outside_the_screenshot_does_not_stop_the_reading(user_folder):
    (user_folder / "layout_echoes.json").write_text('{"npc_box": [5000, 5000, 200, 26]}')
    text, name, title = extract_echoes_areas(cv2.imread(str(ECHOES)))
    assert text and title
    assert not np.array(name).any()


# --- One search per trigger ---


def test_a_click_without_a_quest_searches_once(app, searches, caplog):
    caplog.set_level("INFO")
    app.start("--mode", "retail")
    app.click_npc("Negesúr")
    assert wait_until(lambda: "after retries" in caplog.text)
    assert app.screen.grabs == 10
    assert len(searches) == 1


@needs_tesseract
def test_after_a_quest_a_click_without_one_does_not_search(app, retail, searches, caplog):
    caplog.set_level("INFO")
    app.screen.show(retail)
    app.start("--mode", "retail")
    app.click_npc("Negesúr")
    assert wait_until(lambda: "Playback ended" in caplog.text)

    app.screen.show(np.zeros_like(retail))
    app.click_npc("Dori")
    assert wait_until(lambda: "after retries" in caplog.text)
    assert not searches


def test_a_press_in_echoes_searches_once(app, searches, caplog):
    caplog.set_level("INFO")
    app.start("--mode", "echoes")
    click(Button.middle)
    assert wait_until(lambda: "window not found" in caplog.text)
    assert len(searches) == 1
