"""The reader: a real screenshot in, a reading out."""

import csv

import cv2
import numpy as np
import pytest
from PIL import Image

from khazad.reading.quest_text import TextSourceType
from khazad.reading.reader import Reader
from khazad.screen.static_calibration import update_config
from tests.driver import (
    ECHOES_SHOTS,
    LHAN_GARAN,
    LHAN_GARAN_BOX,
    LHAN_GARAN_TEXT,
    PROJECT_ROOT,
    RETAIL_SHOTS,
    FakeScreen,
    needs_tesseract,
)

SILVER_DEEP = ECHOES_SHOTS / "lotroclient 2026-10-15 19-59-43.png"
# Its title is in the database, but its text is not
SHARPEN = ECHOES_SHOTS / "lotroclient 2026-10-15 20-05-59.png"

with open(RETAIL_SHOTS / "ground_truth.csv", encoding="utf-8", newline="") as f:
    RETAIL_TITLES = [(row["file"], row["expected_title"]) for row in csv.DictReader(f)]


@pytest.fixture
def read(monkeypatch, database):
    """Read a screenshot file or a BGR picture."""

    def read(picture, mode="retail", npc_name=None):
        image = picture if isinstance(picture, np.ndarray) else cv2.imread(str(picture))
        FakeScreen(monkeypatch).show(image)
        return Reader(database, mode).read(image, npc_name)

    return read


@needs_tesseract
def test_retail_reading(read):
    reading = read(LHAN_GARAN, npc_name="Somebody")

    assert reading.title == "To Lhan Garan"
    assert reading.text == LHAN_GARAN_TEXT
    assert reading.source is TextSourceType.OFFLINE_DB
    assert reading.score > 0.9
    # The database knows who says this
    assert reading.npc_name == "Negesúr"
    assert reading.window_found
    assert reading.crops.title.width > 300
    assert reading.crops.text.width > 300


@needs_tesseract
def test_echoes_reading(read):
    reading = read(SILVER_DEEP, "echoes")

    assert reading.title == "Instance: Into the Silver Deep"
    assert reading.source is TextSourceType.OFFLINE_DB
    assert reading.crops.title and reading.crops.text and reading.crops.name


@needs_tesseract
def test_static_reading_has_text_and_no_title(read):
    update_config(LHAN_GARAN_BOX)

    reading = read(LHAN_GARAN, "static", npc_name="Negesúr")

    assert reading.title is None
    assert reading.crops.title is None
    assert LHAN_GARAN_TEXT in reading.text
    assert reading.source is TextSourceType.OCR
    assert reading.score is None
    assert reading.npc_name == "Negesúr"


@needs_tesseract
def test_text_that_is_not_in_the_database_is_the_ocr_text(read):
    reading = read(SHARPEN, "echoes")

    assert reading.title == "Intro: Sharpen Your Skills"
    assert reading.source is TextSourceType.OCR
    assert reading.text == reading.ocr_text != ""


@needs_tesseract
def test_retail_speaks_the_text_for_the_right_class(read):
    """Two quests have this title. The other one explains the skills of a Mariner."""
    reading = read(RETAIL_SHOTS / "Screenshot 2026-10-11 195319.png")

    assert reading.source is TextSourceType.OFFLINE_DB
    assert "a Rune-keeper may use the skill Fiery Ridicule" in reading.text


@needs_tesseract
def test_echoes_speaks_what_is_on_the_screen(read):
    """The database has another passage for this quest, that fits for 52 percent."""
    reading = read(ECHOES_SHOTS / "lotroclient 2026-10-15 19-57-02.png", "echoes")

    assert "between you and me, I'm glad for your help" in reading.text
    assert reading.source is TextSourceType.OCR


@needs_tesseract
@pytest.mark.parametrize("nameplate, speaker", [("", "Bolli"), ("Dori", "Dori")])
def test_echoes_text_in_other_words_still_tells_who_speaks(read, monkeypatch, nameplate, speaker):
    """This passage fits for 69 percent."""
    monkeypatch.setattr("khazad.reading.reader.run_nameplate_ocr", lambda image: nameplate)
    reading = read(ECHOES_SHOTS / "lotroclient 2026-10-15 20-04-54.png", "echoes")

    assert "all the tribute they've been holding on to" in reading.text
    assert reading.source is TextSourceType.OCR
    assert reading.npc_name == speaker


@needs_tesseract
def test_a_title_made_of_noise_brings_no_text_of_another_quest(read, monkeypatch):
    """The colour passes can turn an unreadable title bar into the title of some quest."""
    monkeypatch.setattr("khazad.reading.reader.run_title_ocr_candidates", lambda image: ["Weekly Orders"])
    reading = read(SILVER_DEEP, "echoes")

    assert reading.title == "Weekly Orders"
    assert reading.source is TextSourceType.OCR
    assert reading.text == reading.ocr_text != ""
    assert not reading.npc_name


def test_the_read_key_without_a_click_is_not_an_npc(read, monkeypatch, database):
    """Three NPCs say this text. Without a click one of them is better than the stand-in name."""
    passage = next(p for p in database._passages_by_title["venturing forth"] if p.npc_name == "Santtu")
    monkeypatch.setattr("khazad.reading.reader.extract_quest_areas", lambda image, search: ("title", "text"))
    monkeypatch.setattr("khazad.reading.reader.run_title_ocr_candidates", lambda image: [passage.title])
    monkeypatch.setattr("khazad.reading.reader.run_ocr", lambda image, **kwargs: [passage.text])

    reading = read(np.zeros((10, 10, 3), dtype=np.uint8), "retail", None)

    assert reading.npc_name in ("Santtu", "Valtteri", "Eija")


@pytest.mark.parametrize("mode", ["retail", "echoes"])
def test_a_picture_without_a_quest_window(read, mode):
    reading = read(np.zeros((1440, 2560, 3), dtype=np.uint8), mode)

    assert not reading.window_found
    assert reading.text == ""


@needs_tesseract
def test_a_quest_window_without_text(read):
    update_config((0, 0, 400, 200))

    reading = read(np.zeros((1440, 2560, 3), dtype=np.uint8), "static")

    assert reading.window_found
    assert reading.text == ""


@needs_tesseract
@pytest.mark.parametrize("colour", ["red", "blue"])
def test_echoes_reads_a_title_in_every_colour(read, monkeypatch, colour):
    """The colour of a title depends on the level of the quest."""
    from khazad.screen.echoes import extract_echoes_areas

    image = cv2.imread(str(SILVER_DEEP))
    FakeScreen(monkeypatch).show(image)
    title = np.array(extract_echoes_areas(image)[2])[:, :, ::-1]
    where = cv2.matchTemplate(image, title.copy(), cv2.TM_SQDIFF)
    x, y = cv2.minMaxLoc(where)[2]
    bar = image[y : y + title.shape[0], x : x + title.shape[1]]
    letters = bar[:, :, 1].copy()
    bar[:] = np.minimum(bar, 40)
    bar[:, :, 2 if colour == "red" else 0] = letters

    reading = read(image, "echoes")

    assert reading.title == "Instance: Into the Silver Deep"
    # Voice Lab shows the pass that could read this colour, not the first one
    assert reading.title_ocr.startswith("INSTANCE: INTO")


@needs_tesseract
@pytest.mark.parametrize("file, title", RETAIL_TITLES, ids=[file[-10:-4] for file, _ in RETAIL_TITLES])
def test_the_title_of_every_retail_screenshot(read, database, file, title):
    assert database.find_title([read(RETAIL_SHOTS / file).title]) == database.find_title([title])


@needs_tesseract
@pytest.mark.parametrize(
    "picture, mode", [(LHAN_GARAN, "retail"), (SHARPEN, "echoes")], ids=["database text", "OCR text"]
)
def test_voice_lab_shows_what_the_narrator_says(monkeypatch, database, reader, picture, mode):
    from khazad.app.narrator import NarratorEngine
    from khazad.lab import screenshot_tester

    image = cv2.imread(str(picture))
    FakeScreen(monkeypatch).show(image)
    monkeypatch.setattr(screenshot_tester, "_DB", database)

    NarratorEngine(database, reader.voice, mode).read_aloud(image)
    result = screenshot_tester.run_test(image[:, :, ::-1], mode)

    assert reader.speaker.text
    assert result["narrated_text"] == reader.speaker.text


@pytest.mark.parametrize("npc, voice", [("Negesúr", "Male Man"), ("", "narrator")])
def test_the_preview_has_the_voice_of_the_narrator_for_an_unknown_npc(monkeypatch, database, reader, npc, voice):
    from khazad.lab import guided_setup

    monkeypatch.setattr(guided_setup, "_DB", database)
    monkeypatch.setitem(guided_setup._BACKENDS, "cpu", reader.voice)
    assert guided_setup.resolve_voice(npc, "cpu")["voice_id"] == voice


def test_voice_lab_says_when_there_is_no_window(database, monkeypatch):
    from khazad.lab import screenshot_tester

    monkeypatch.setattr(screenshot_tester, "_DB", database)
    result = screenshot_tester.run_test(np.zeros((1440, 2560, 3), dtype=np.uint8), "retail")
    assert result["verdict"] == "NO WINDOW"


@pytest.mark.parametrize(
    "file",
    ["khazad/app/narrator.py", "khazad/app/modes.py", "khazad/lab/screenshot_tester.py", "khazad/lab/guided_setup.py", "eval/run_eval.py"],
)
def test_only_the_reader_finds_windows_and_runs_ocr(file):
    text = (PROJECT_ROOT / file).read_text(encoding="utf-8")
    for step in ("khazad.reading.ocr", "khazad.screen.retail", "khazad.screen.echoes", "khazad.screen.static_box", "match_quest_text"):
        assert step not in text


# How the quest text ends in each Echoes screenshot. OCR reads the last quote mark of some as "!"
ECHOES_ENDS = {
    "19-53-21": "give him a hand.'",
    "19-57-02": "Thorin wants everyone there!!",
    "19-57-41": "caught unawares and detenceless.'",
    "19-58-11": "Let's gol!",
    "19-59-43": "'Follow me!'",
    "20-04-11": "Time is wasting!'",
    "20-04-54": "he's been waiting for you.'",
    "20-05-21": "sharpen your skills.'",
    "20-05-59": "that won't be a problem!\"",
    "20-07-36": "about those pesky Dourhands....'",
    "20-08-23": "to keep away the chill.'",
    "20-08-41": "around the frozen pond and through the doors.'",
    "20-11-03": "The entrance to the Pit is there.'",
    "20-11-08": "The entrance to the Pit is there.'",
}


@needs_tesseract
@pytest.mark.parametrize("time", ECHOES_ENDS)
def test_echoes_speaks_only_the_quest_text(read, time):
    text = read(ECHOES_SHOTS / f"lotroclient 2026-10-15 {time}.png", "echoes").text
    assert text.startswith("'")
    assert text.endswith(ECHOES_ENDS[time])


@needs_tesseract
def test_colour_codes_are_not_spoken(read):
    text = read(RETAIL_SHOTS / "Screenshot 2026-10-11 194426.png").text
    assert "Completing this quest will make the game significantly more difficult" in text
    assert "rgb" not in text


@needs_tesseract
@pytest.mark.parametrize(
    "time, box, name",
    [
        ("19-53-21", (780, 809, 278, 30), "GLOIN"),
        ("20-04-11", (613, 802, 278, 30), "GANDALF"),
        ("20-04-54", (613, 802, 278, 30), "BOLLI"),
        ("20-05-21", (613, 802, 278, 30), "DORI"),
        ("20-08-41", (613, 802, 278, 30), "OTUR"),
        ("20-11-03", (1407, 519, 278, 30), "SELUR"),
        # The plate of a trainer has a second line, "Hunter Trainer". A smaller box cuts it in half
        ("20-05-59", (613, 802, 278, 44), "REKLAR"),
        ("20-05-59", (613, 803, 275, 28), "REKLAR"),
    ],
)
def test_the_name_on_an_echoes_nameplate(time, box, name):
    from khazad.reading.ocr import run_nameplate_ocr

    x, y, w, h = box
    image = cv2.imread(str(ECHOES_SHOTS / f"lotroclient 2026-10-15 {time}.png"))[y : y + h, x : x + w]
    assert run_nameplate_ocr(Image.fromarray(image[:, :, ::-1])).upper() == name


def test_a_name_that_the_game_never_filled_in_is_no_name(database):
    speakers = {passage.npc_name for passages in database._passages_by_title.values() for passage in passages}
    assert "I NEED A NAME" not in speakers
