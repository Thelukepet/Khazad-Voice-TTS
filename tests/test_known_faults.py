"""Faults from docs/2.0/AUDIT.md that are not fixed yet.

Each test states the right behaviour and is expected to fail. The ticket that fixes the fault removes
the mark and moves the test to the file of its subject. Some faults are marked in those files already:
B11 and B12 in test_starting_modes.py, D1 and D2 in test_installer_update.py.

No test here:
- A1 to A4 and A7: they happen while installing packages or in start scripts. Tickets #15 and #16.
- B9: overstated. D5: fixed by conftest.py. E1 to E10: structure, not behaviour.
- C7: its fix needs a new line format in the game plugin. Ticket #10.
- The second half of C8, a follow-up quest in the same window. It will get a key instead. Ticket #11.
"""

import os
import re
import sys
import threading
import time
import types
from pathlib import Path

import cv2
import numpy as np
import pytest

from khazad.screen.static_calibration import update_config
from khazad.settings.config import ConfigManager
from tests.driver import (
    ECHOES_SHOTS,
    LHAN_GARAN,
    LHAN_GARAN_BOX,
    LHAN_GARAN_TEXT,
    RETAIL_SHOTS,
    Button,
    FakeScreen,
    Key,
    click,
    fault,
    needs_tesseract,
    press_key,
    wait_until,
)


@pytest.fixture
def picture_reader(reader, database, monkeypatch):
    """Reads a screenshot aloud with the real recognition and database. Returns the spoken text."""
    from khazad.app.narrator import NarratorEngine
    from khazad.screen.echoes import extract_echoes_areas

    def read(picture, mode="retail"):
        image = cv2.imread(str(picture)) if isinstance(picture, Path) else picture
        FakeScreen(monkeypatch).show(image)
        engine = NarratorEngine(database, reader.voice, mode=mode)
        if mode == "retail":
            engine.process_retail(None, image, "Dori")
        else:
            engine.process_capture(*extract_echoes_areas(image))
        return reader.speaker.text

    return read


# --- A. Users hear nothing ---


@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
@fault("A5", "The program waits forever when making speech fails")
def test_reading_goes_on_after_a_sentence_that_fails(reader):
    def fail(text):
        if text == "One.":
            raise RuntimeError("voice engine failed")

    reader.voice.before_generate = fail
    reading = threading.Thread(target=reader.read, args=("One.", "Two."), daemon=True)
    reading.start()
    reading.join(2)
    hangs = reading.is_alive()
    reader.engine.stop()
    reading.join(5)
    assert not hangs
    assert reader.speaker.text == "Two."


@fault("A6", "Silence is not reported")
def test_silence_is_reported(reader, caplog):
    reader.voice.generate = lambda text, voice: np.array([], dtype=np.float32)
    reader.read("One.")
    assert [r for r in caplog.records if r.levelname in ("WARNING", "ERROR")]


@fault("A8", "Echoes stops when the screen grab fails")
def test_echoes_goes_on_after_a_failed_screen_grab(app):
    app.screen.fail = True
    app.start("--mode", "echoes")
    click(Button.middle)
    assert not wait_until(lambda: not app.running, timeout=1), repr(app.error)


@fault("A9", "Reading stops without the NLTK sentence data", raises=LookupError)
def test_reads_without_sentence_data(reader, monkeypatch):
    monkeypatch.setattr("nltk.data.path", [])
    # The tokenizer is remembered after the first use
    import nltk.tokenize

    nltk.tokenize._get_punkt_tokenizer.cache_clear()
    reader.read("One.", "Two.")
    assert reader.speaker.text == "One. Two."


# --- B. Wrong or missing speech ---


@fault("B1", "Of quests with the same title only the last one is known")
def test_finds_the_right_quest_among_equal_titles(database):
    text = (
        "Halbarad is at the camp in the Gravenwood, trying to decide how to safely proceed with "
        "the Grey Company's mission and how to help Théodred at the same time."
    )
    match = database.match_quest_text("Book 5, Chapter 1: Separate Ways", text)
    assert match and match["text"] == text


@needs_tesseract
@fault("B2", "Echoes speaks a retail passage that is not on the screen")
def test_echoes_speaks_what_is_on_the_screen(picture_reader):
    spoken = picture_reader(ECHOES_SHOTS / "lotroclient 2026-10-15 19-57-02.png", "echoes")
    assert "between you and me, I'm glad for your help" in spoken


@needs_tesseract
@fault("B3", "Echoes speaks junk before the text and the objective after it")
def test_echoes_speaks_only_the_quest_text(picture_reader):
    spoken = picture_reader(ECHOES_SHOTS / "lotroclient 2026-10-15 20-08-41.png", "echoes")
    assert spoken.startswith("'Remember our time in the Silver Deep?")
    assert spoken.endswith("around the frozen pond and through the doors.'")


@needs_tesseract
@fault("B4", "Colour codes are spoken")
def test_colour_codes_are_not_spoken(picture_reader):
    spoken = picture_reader(RETAIL_SHOTS / "Screenshot 2026-10-11 194426.png")
    assert "Completing this quest will make the game significantly more difficult" in spoken
    assert "rgb" not in spoken


@fault("B5", "OCR cleanup breaks good text")
@pytest.mark.parametrize("text", ["'Tis a fine day.", "'let us go.'", "Bring me 1 piece of Ore."])
def test_cleanup_keeps_good_text(text):
    from khazad.reading.cleanup import clean_ocr_errors

    assert clean_ocr_errors([text]) == [text]


@fault("B6", "A choice between two words is not resolved")
def test_a_choice_by_gender_is_resolved(database):
    # Without a known gender the form without a mark is used: ${PLAYER:sister[f]|brother}
    match = database.match_quest_text(
        "Instance: Hatred of Bear and Man",
        "'Ofolmóth was last seen among the ruins just ahead. Let us go forward with caution, my brother.'",
    )
    assert match["text"].endswith("with caution, my brother.'")


@pytest.fixture
def omnivoice(monkeypatch):
    """The OmniVoice engine with the shipped voices and without its model."""
    model = types.SimpleNamespace(generate=lambda **kwargs: [np.zeros(10, dtype=np.float32)])
    package = types.SimpleNamespace(
        OmniVoice=types.SimpleNamespace(from_pretrained=lambda *args, **kwargs: model)
    )
    torch = types.SimpleNamespace(
        float16="float16",
        Tensor=type("Tensor", (), {}),
        cuda=types.SimpleNamespace(is_available=lambda: False),
    )
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "omnivoice", package)
    monkeypatch.delitem(sys.modules, "khazad.speech.omnivoice", raising=False)
    from khazad.speech.engines import get_tts_backend

    engine = get_tts_backend("gpu")
    assert engine.backend_id == "omnivoice"
    yield engine
    sys.modules.pop("khazad.speech.omnivoice", None)


@pytest.mark.parametrize(
    "race, group",
    [
        ("Man", "man_male"),
        pytest.param("Men", "man_male", marks=fault("B7", "No voice for this race")),
        pytest.param("Race of Man", "man_male", marks=fault("B7", "No voice for this race")),
        pytest.param("Beorning", "man_male", marks=fault("B7", "No voice for this race")),
    ],
)
def test_omnivoice_has_a_voice_for_every_people(omnivoice, race, group):
    assert omnivoice.pick_voice("Male", race)[1] == group


@fault("B8", "Kokoro voices are forgotten at the next start")
def test_kokoro_remembers_voices_after_a_restart(reader):
    picks = iter(["am_onyx", "am_puck"])
    reader.voice.pick_voice = lambda gender, race: (next(picks), "elf male")
    reader.read("One.")
    reader.engine = None
    reader.read("Two.")
    assert reader.speaker.voices == {"am_onyx"}


@fault("B10", "An unknown NPC keeps the narrator voice for good")
def test_an_npc_that_becomes_known_gets_its_own_voice(reader):
    reader.read("One.", npc="Nobody")
    reader.npcs.lookup.side_effect = lambda name: ("Female", "Elf", name)
    reader.read("Two.", npc="Nobody")
    assert reader.speaker.heard[-1] == ("Two.", "Female Elf")


# --- C. Finding the window, and triggers ---


@needs_tesseract
@pytest.mark.parametrize(
    "border",
    [
        pytest.param((0, 440), marks=fault("C1", "Nothing is found on an ultrawide screen")),
        pytest.param((360, 640), marks=fault("C2", "Nothing is found on 4K without scaling")),
    ],
)
def test_finds_the_window_on_a_larger_screen(picture_reader, border):
    """The game keeps the size of its windows, so a larger screen only adds space around them."""
    high, wide = border
    larger = cv2.copyMakeBorder(
        cv2.imread(str(LHAN_GARAN)), high, high, wide, wide, cv2.BORDER_CONSTANT, value=(40, 50, 45)
    )
    assert picture_reader(larger) == LHAN_GARAN_TEXT


@needs_tesseract
@fault("C3", "Retail keeps using the fixed box after static calibration")
def test_retail_finds_the_window_after_static_calibration(app, caplog):
    caplog.set_level("INFO")
    update_config((1700, 1000, 100, 100))
    app.screen.show(LHAN_GARAN)
    app.start("--mode", "retail")
    app.click_npc("Negesúr")
    assert wait_until(lambda: re.search("Playback ended|after retries|OCR empty", caplog.text))
    assert app.speaker.text == LHAN_GARAN_TEXT


@needs_tesseract
@fault("C3", "--mode static does not switch to the fixed box")
def test_static_mode_reads_the_box_when_the_setting_says_auto(app, caplog):
    caplog.set_level("INFO")
    x, y, width, height = LHAN_GARAN_BOX
    # Only the text, without the window around it, so nothing but the box can find it
    text_only = np.zeros((1440, 2560, 3), dtype=np.uint8)
    text_only[y : y + height, x : x + width] = cv2.imread(str(LHAN_GARAN))[
        y : y + height, x : x + width
    ]
    update_config(LHAN_GARAN_BOX)
    ConfigManager().config.set("TTSSettings", "quest_window_mode", "auto")
    app.screen.show(text_only)
    app.start("--mode", "static")
    click(Button.middle)
    assert wait_until(lambda: re.search("Playback ended|Window not found", caplog.text))
    assert LHAN_GARAN_TEXT in app.speaker.text


@fault("C4", "The key chosen in static calibration does nothing")
def test_the_chosen_key_reads(app):
    update_config(LHAN_GARAN_BOX, "f8")
    app.start("--mode", "static")
    press_key(Key.f8)
    assert wait_until(lambda: app.screen.grabs, timeout=0.5)


@pytest.fixture
def watched(tmp_path, monkeypatch):
    """A watched Script.log with three old names. ``names`` are the names the watcher reports."""
    from khazad.triggers.script_log import watch_npc_file

    log = tmp_path / "Script.log"
    log.write_text("Bilbo\nBalin\nDwalin\n")
    state = types.SimpleNamespace(log=log, names=[], looks=0)
    done, ready = threading.Event(), threading.Event()
    real_getsize = os.path.getsize

    def getsize(path):
        if str(path) == str(log):
            if done.is_set():
                raise SystemExit
            state.looks += 1
        return real_getsize(path)

    monkeypatch.setattr(os.path, "getsize", getsize)
    monkeypatch.setattr(
        threading, "excepthook", lambda args: None
    )  # SystemExit is how the watcher ends
    thread = threading.Thread(
        target=watch_npc_file, args=(state.names.append, str(log), ready), daemon=True
    )
    thread.start()
    assert ready.wait(5)
    yield state
    done.set()
    thread.join(5)
    assert not thread.is_alive()


def test_the_watcher_reports_new_names_only(watched):
    with open(watched.log, "a", encoding="utf-8") as f:
        f.write("Glóin\n\n  Óin  \n")
    assert wait_until(lambda: len(watched.names) >= 2, timeout=5)
    assert watched.names == ["Glóin", "Óin"]


@fault("C5", "The Script.log watcher never rests and fills a CPU core")
def test_the_watcher_rests_between_looks(watched):
    watched.looks = 0
    time.sleep(0.5)
    assert watched.looks < 50


@fault("C6", "Names are missed after Script.log became shorter")
def test_the_watcher_follows_a_new_script_log(watched):
    watched.log.write_text("Ori\n")
    assert wait_until(lambda: watched.names, timeout=1)


@needs_tesseract
@fault("C8", "The window must open within three seconds")
def test_retail_waits_for_a_slow_window(app, caplog):
    caplog.set_level("INFO")
    app.screen.show_later(LHAN_GARAN, after_grabs=4)
    app.start("--mode", "retail")
    app.click_npc("Negesúr")
    assert wait_until(lambda: re.search("Playback ended|after retries", caplog.text))
    assert app.speaker.text == LHAN_GARAN_TEXT


@fault("C9", "Echoes ignores the sensitivity setting")
def test_echoes_uses_the_sensitivity_setting(monkeypatch, restart):
    from khazad.screen.echoes import extract_echoes_areas

    FakeScreen(monkeypatch)
    image = cv2.imread(str(ECHOES_SHOTS / "lotroclient 2026-10-15 20-05-21.png"))
    restart().config.set("Detection", "template_threshold", "1.01")
    assert extract_echoes_areas(image)[0] is None


# --- D. User data at risk ---


@fault("D3", "The settings keep pointing at the old install folder")
def test_a_moved_program_uses_its_new_folder(monkeypatch, tmp_path, restart):
    monkeypatch.setattr(ConfigManager, "_find_project_root", staticmethod(lambda: tmp_path))
    assert Path(restart().get_str("Paths", "templates_dir")) == tmp_path / "templates"


@fault("D4", "A crash while saving destroys the voice memory")
def test_a_crash_while_saving_keeps_the_old_voices():
    from khazad.voices.memory import load_npc_memory, save_npc_memory

    save_npc_memory({"gimli": {"voice_id": "dwarf_male|1"}}, "retail")
    with pytest.raises(TypeError):
        save_npc_memory({"gimli": object()}, "retail")  # Fails halfway through writing
    assert load_npc_memory("retail") == {"gimli": {"voice_id": "dwarf_male|1"}}


@fault("D4", "A broken voice memory is silently treated as empty")
def test_a_broken_voice_memory_is_kept_as_a_copy(user_folder):
    from khazad.voices.memory import load_npc_memory, save_npc_memory

    broken = '{"gimli": {"voice_id": "dwarf_ma'
    (user_folder / "npc_memory_retail_omnivoice.json").write_text(broken)
    save_npc_memory({**load_npc_memory("retail"), "dori": {}}, "retail")
    assert broken in [path.read_text() for path in user_folder.iterdir() if path.is_file()]


@fault("D6", "Guided Setup puts back the settings from when the page was opened")
def test_guided_setup_keeps_changes_made_in_the_other_tab(restart):
    from khazad.lab.settings_page import get_current_settings, save_settings
    from khazad.lab.ui import create_ui

    handlers = {f.fn.__name__: f.fn for f in create_ui().fns.values() if f.fn}
    save_settings(0.4, 0.9, 1.1, 32, 0.8, "auto", 1)
    handlers["gs_save"](0.3, 1.2)

    settings = get_current_settings()
    assert (settings["volume"], settings["speed"]) == (0.3, 1.2)
    assert (settings["omnivoice_volume"], settings["steps"]) == (0.9, 32)
