"""Each mode, from a trigger and a real screenshot to the spoken text.

The expected sentences are what the screenshots show.
"""

import json
import threading
import types

import cv2
import numpy as np
import pytest

from khazad.app import modes
from khazad.screen.static_calibration import update_config
from khazad.settings.config import ConfigManager
from khazad.triggers.keys import Keys
from tests.driver import (
    ECHOES_SHOTS,
    LHAN_GARAN,
    LHAN_GARAN_BOX,
    LHAN_GARAN_TEXT,
    RETAIL_SHOTS,
    Button,
    Key,
    click,
    fault,
    needs_tesseract,
    press_key,
    wait_until,
)

DORI = ECHOES_SHOTS / "lotroclient 2026-10-15 20-05-21.png"
OTUR = ECHOES_SHOTS / "lotroclient 2026-10-15 19-58-11.png"
# The black box with the NPC name in both screenshots
NAMEPLATE = [613, 803, 275, 28]


@pytest.fixture
def static_app(app):
    """The program after static calibration on the Lhan Garan screenshot."""
    update_config(LHAN_GARAN_BOX)
    app.screen.show(LHAN_GARAN)
    return app


def speech_ended(app, caplog, times: int = 1) -> bool:
    return wait_until(lambda: caplog.text.count("Playback ended") >= times)


@pytest.fixture(autouse=True)
def _logs(caplog):
    caplog.set_level("INFO")


@needs_tesseract
class TestRetail:
    def test_a_clicked_npc_is_read_aloud(self, app, caplog):
        app.screen.show(LHAN_GARAN)
        app.start("--mode", "retail")

        app.click_npc("Negesúr")

        assert speech_ended(app, caplog)
        assert app.speaker.text == LHAN_GARAN_TEXT
        assert app.speaker.voices == {"Male Man"}

    def test_a_plugin_that_does_not_mark_its_lines_works_too(self, app, caplog):
        app.screen.show(LHAN_GARAN)
        app.start("--mode", "retail")

        app.write_log("Negesúr")

        assert speech_ended(app, caplog)
        assert app.speaker.text == LHAN_GARAN_TEXT

    def test_other_lines_do_not_start_a_reading(self, app, caplog):
        app.screen.show(LHAN_GARAN)
        app.start("--mode", "retail")
        app.click_npc("Negesúr")
        assert speech_ended(app, caplog)
        app.clock.advance(3)

        app.write_log("[Trade] Bifur: selling a sword")
        assert not wait_until(lambda: caplog.text.count("New NPC detected") > 1, timeout=0.5)

        app.click_npc("Negesúr")
        assert speech_ended(app, caplog, times=2)
        assert app.screen.grabs == 2

    def test_waits_for_a_window_that_opens_late(self, app, caplog):
        app.screen.show_later(LHAN_GARAN, after_grabs=2)
        app.start("--mode", "retail")

        app.click_npc("Negesúr")

        assert speech_ended(app, caplog)
        assert app.speaker.text == LHAN_GARAN_TEXT
        assert app.screen.grabs == 3

    def test_the_same_npc_twice_in_a_row_is_read_once(self, app, caplog):
        app.screen.show(LHAN_GARAN)
        app.start("--mode", "retail")

        app.click_npc("Negesúr")
        assert speech_ended(app, caplog)
        app.click_npc("Negesúr")
        assert wait_until(lambda: "Skipping stale trigger" in caplog.text)
        assert app.speaker.text == LHAN_GARAN_TEXT

        app.clock.advance(3)
        app.click_npc("Negesúr")
        assert speech_ended(app, caplog, times=2)
        assert app.speaker.text == f"{LHAN_GARAN_TEXT} {LHAN_GARAN_TEXT}"

    def test_voice_mix_uses_the_narrator_outside_quotes(self, app, caplog):
        app.screen.show(RETAIL_SHOTS / "Screenshot 2026-10-11 195319.png")
        app.start("--mode", "retail", "--voice-mix")

        app.click_npc("Tegwyn")

        assert speech_ended(app, caplog)
        voices = {text: voice for text, voice in app.speaker.heard}
        assert voices["Tegwyn nods."] == "narrator"
        assert voices["'Interesting."] == "Male Man"


def test_retail_gives_up_when_no_window_opens(app, caplog):
    app.start("--mode", "retail")

    app.click_npc("Negesúr")

    assert wait_until(lambda: "no quest text found on screen after retries" in caplog.text)
    assert app.screen.grabs == 10
    assert app.speaker.heard == []
    assert app.running


@needs_tesseract
class TestEchoes:
    @pytest.fixture(autouse=True)
    def _nameplate(self, user_folder):
        offsets = {
            "body_left_margin": 11,
            "body_top_margin": 10,
            "body_right_padding": 0,
            "body_bottom_padding": 0,
        }
        (user_folder / "layout_echoes.json").write_text(
            json.dumps(
                {"resolution": "2560x1440", "offsets": offsets, "npc_box": NAMEPLATE}
            )
        )

    def test_a_middle_click_is_read_aloud(self, app, caplog):
        app.screen.show(DORI)
        app.start("--mode", "echoes")

        click(Button.middle)

        assert speech_ended(app, caplog)
        # OCR reads the name Dáin without its accent
        assert app.speaker.text == (
            "'Can you believe how the Dourhands let this place go? Dain was right to "
            "mistrust the word of their envoy. \"We cannot pay the tribute,\" indeed! "
            "'We should confront these Dourhands about their poor stewardship, but "
            "before we do, you need to sharpen your skills.'"
        )

    @pytest.mark.parametrize(
        "picture",
        [
            OTUR,
            pytest.param(DORI, marks=fault("B12", "The nameplate Dori is read as Dior, a man")),
        ],
    )
    def test_the_nameplate_decides_the_voice(self, app, caplog, picture):
        app.screen.show(picture)
        app.start("--mode", "echoes")

        click(Button.middle)

        assert speech_ended(app, caplog)
        assert app.speaker.voices == {"Male Dwarf"}

    @fault("B11", "The stand-in name Unknown is matched to an NPC called Lunwen")
    def test_the_narrator_reads_without_a_nameplate(self, app, caplog, user_folder):
        (user_folder / "layout_echoes.json").unlink()
        app.screen.show(DORI)
        app.start("--mode", "echoes")

        click(Button.middle)

        assert speech_ended(app, caplog)
        assert app.speaker.voices == {"narrator"}

    def test_no_quest_window(self, app, capsys):
        app.start("--mode", "echoes")
        click(Button.middle)
        printed = []
        assert wait_until(
            lambda: printed.append(capsys.readouterr().out) or "Ready." in "".join(printed)
        )
        assert "If it is open, check the calibration." in "".join(printed)
        assert app.speaker.heard == []
        assert app.running


@needs_tesseract
class TestStatic:
    def test_a_middle_click_is_read_aloud(self, static_app, caplog):
        static_app.start("--mode", "static")
        static_app.click_npc("Negesúr")
        assert wait_until(lambda: "NPC tracked from log: Negesúr" in caplog.text)
        assert static_app.speaker.heard == []

        click(Button.middle)

        assert speech_ended(static_app, caplog)
        # Static mode has no quest title, so this is the OCR text, with a second quote mark in front
        assert static_app.speaker.text == "'" + LHAN_GARAN_TEXT
        assert static_app.speaker.voices == {"Male Man"}

    def test_the_last_clicked_npc_decides_the_voice(self, static_app, caplog):
        static_app.start("--mode", "static")
        static_app.click_npc("Negesúr")
        static_app.click_npc("Dori")
        assert wait_until(lambda: "NPC tracked from log: Dori" in caplog.text)

        click(Button.middle)

        assert speech_ended(static_app, caplog)
        assert static_app.speaker.voices == {"Male Dwarf"}

    @fault("B11", "The stand-in name [MANUAL] is matched to an NPC called Maendal")
    def test_the_narrator_reads_when_no_npc_was_clicked(self, static_app, caplog):
        static_app.start("--mode", "static")

        click(Button.middle)

        assert speech_ended(static_app, caplog)
        assert static_app.speaker.voices == {"narrator"}

    @pytest.mark.parametrize("seconds, used", [(50, True), (61, False)])
    def test_a_clicked_npc_counts_for_a_minute(self, static_app, caplog, seconds, used):
        static_app.start("--mode", "static")
        static_app.click_npc("Negesúr")
        assert wait_until(lambda: "NPC tracked from log: Negesúr" in caplog.text)
        static_app.clock.advance(seconds)

        click(Button.middle)

        assert speech_ended(static_app, caplog)
        # After a minute it should be the narrator, see fault B11
        assert ("Male Man" in static_app.speaker.voices) is used


@needs_tesseract
@pytest.mark.parametrize("mode", ["retail", "echoes", "static"])
def test_f12_stops_the_speech(app, caplog, mode):
    if mode == "static":
        update_config(LHAN_GARAN_BOX)
    app.screen.show(DORI if mode == "echoes" else LHAN_GARAN)
    app.voice.seconds = 60
    app.start("--mode", mode)
    app.click_npc("Negesúr") if mode == "retail" else click(Button.middle)
    assert wait_until(lambda: app.speaker.heard)

    press_key(Key.f12)

    assert speech_ended(app, caplog)
    assert len(app.speaker.heard) == 1
    assert app.running


@pytest.mark.parametrize("mode", ["echoes", "static"])
@pytest.mark.parametrize("button", [Button.left, Button.right])
def test_other_mouse_buttons_do_nothing(app, mode, button):
    app.start("--mode", mode)
    click(button)
    assert not wait_until(lambda: app.screen.grabs, timeout=0.3)


@needs_tesseract
@pytest.mark.parametrize("mode", ["retail", "echoes", "static"])
def test_a_failed_screen_grab_gives_a_message_and_the_app_goes_on(app, caplog, mode):
    def trigger():
        app.click_npc("Negesúr") if mode == "retail" else click(Button.middle)

    if mode == "static":
        update_config(LHAN_GARAN_BOX)
    app.screen.show(DORI if mode == "echoes" else LHAN_GARAN)
    app.screen.fail = True
    app.start("--mode", mode)
    trigger()
    message = "Could not take a screenshot: screen grab failed"
    assert wait_until(lambda: message in caplog.text), repr(app.error)

    app.screen.fail = False
    if mode == "retail":
        # The rest of the attempts may still see the window, else a new click does
        app.click_npc("Dori")
    else:
        trigger()

    assert speech_ended(app, caplog)
    assert app.running


@pytest.mark.parametrize("result", [None, np.zeros((0, 0, 3), dtype=np.uint8)], ids=["nothing", "empty"])
def test_a_screen_grab_without_a_picture_counts_as_failed(monkeypatch, caplog, result):
    from khazad.screen.grab import take_screenshot

    monkeypatch.setattr("PIL.ImageGrab.grab", lambda: result)
    assert take_screenshot() is None
    assert "Could not take a screenshot" in caplog.text


def choose_keys(**values):
    ConfigManager().change("Keys", values)


@needs_tesseract
class TestTheModeDecides:
    def test_retail_finds_the_window_after_static_calibration(self, app, caplog, capsys):
        update_config((1700, 1000, 100, 100))
        ConfigManager().change("TTSSettings", {"quest_window_mode": "static"})  # As version 3 saved it
        app.screen.show(LHAN_GARAN)
        app.start("--mode", "retail")

        app.click_npc("Negesúr")

        assert speech_ended(app, caplog)
        assert app.speaker.text == LHAN_GARAN_TEXT
        assert "To use the box you drew, start Static mode" in capsys.readouterr().out

    def test_static_reads_the_box(self, app, caplog):
        x, y, width, height = LHAN_GARAN_BOX
        # Only the text, without the window around it, so nothing but the box can find it
        text_only = np.zeros((1440, 2560, 3), dtype=np.uint8)
        part = np.s_[y : y + height, x : x + width]
        text_only[part] = cv2.imread(str(LHAN_GARAN))[part]
        update_config(LHAN_GARAN_BOX)
        ConfigManager().change("TTSSettings", {"quest_window_mode": "auto"})
        app.screen.show(text_only)
        app.start("--mode", "static")

        click(Button.middle)

        assert speech_ended(app, caplog)
        assert LHAN_GARAN_TEXT in app.speaker.text


def test_a_box_outside_the_screen_gives_a_message(app, caplog):
    update_config((5000, 100, 100, 100))
    app.start("--mode", "static")
    click(Button.middle)
    assert wait_until(lambda: "is not on this screen" in caplog.text)
    assert app.running


@needs_tesseract
class TestChosenKeys:
    @pytest.mark.parametrize("mode", ["retail", "echoes", "static"])
    def test_other_read_and_stop_keys(self, app, caplog, mode):
        update_config(LHAN_GARAN_BOX)
        choose_keys(**{f"{mode}_read_key": "f7"}, stop_key="mouse4")
        app.screen.show(DORI if mode == "echoes" else LHAN_GARAN)
        app.voice.seconds = 60
        app.start("--mode", mode)

        click(Button.middle)
        press_key(Key.f12)
        assert not wait_until(lambda: app.screen.grabs, timeout=0.3)
        press_key(Key.f7)
        assert wait_until(lambda: app.speaker.heard)
        click(Button.x1)

        assert speech_ended(app, caplog)
        assert app.screen.grabs == 1

    def test_the_key_from_static_calibration(self, app, caplog):
        update_config(LHAN_GARAN_BOX, "f8")
        app.screen.show(LHAN_GARAN)
        app.start("--mode", "static")
        press_key(Key.f8)
        assert speech_ended(app, caplog)
        assert LHAN_GARAN_TEXT in app.speaker.text

    def test_an_unknown_key_gives_a_message_and_the_default(self, app, caplog):
        choose_keys(static_read_key="banana")
        app.start("--mode", "static")
        assert "There is no key 'banana'" in caplog.text
        click(Button.middle)
        assert wait_until(lambda: app.screen.grabs)

    def test_a_follow_up_quest_in_retail_has_the_voice_of_the_last_npc(self, app, caplog):
        choose_keys(retail_read_key="f7")
        app.screen.show(LHAN_GARAN)
        app.start("--mode", "retail")
        app.click_npc("Negesúr")
        assert speech_ended(app, caplog)

        app.clock.advance(50)  # A minute after the click, but not after the reading
        press_key(Key.f7)
        assert speech_ended(app, caplog, times=2)
        app.clock.advance(50)
        press_key(Key.f7)

        assert speech_ended(app, caplog, times=3)
        assert caplog.text.count("Using tracked NPC: Negesúr") == 2
        assert app.speaker.voices == {"Male Man"}

    def test_retail_without_automatic_reading(self, app, caplog):
        choose_keys(automatic_reading=False)
        app.screen.show(LHAN_GARAN)
        app.start("--mode", "retail")
        app.click_npc("Negesúr")
        assert wait_until(lambda: "NPC tracked from log: Negesúr" in caplog.text)
        assert not wait_until(lambda: app.screen.grabs, timeout=0.3)

        click(Button.middle)

        assert speech_ended(app, caplog)
        assert app.speaker.text == LHAN_GARAN_TEXT
        assert app.speaker.voices == {"Male Man"}


def test_retail_ignores_the_middle_mouse_button_when_no_key_was_chosen(app):
    app.start("--mode", "retail")
    click(Button.middle)
    assert not wait_until(lambda: app.screen.grabs, timeout=0.3)


@needs_tesseract
class TestLookingForTenSeconds:
    def test_a_window_that_opens_after_nine_seconds(self, app, caplog):
        app.screen.show_later(LHAN_GARAN, after_grabs=9)
        app.start("--mode", "retail")
        app.click_npc("Negesúr")
        assert speech_ended(app, caplog)
        assert app.speaker.text == LHAN_GARAN_TEXT


@pytest.fixture
def session(monkeypatch, tmp_path):
    """A mode with a narrator that only notes what it must read. ``start(mode, keys)`` runs it in a thread."""
    monkeypatch.setattr(modes, "take_screenshot", lambda: "screenshot")
    log = tmp_path / "Script.log"
    log.write_text("")
    state = types.SimpleNamespace(looks=[], spoken=[], found=False, on_look=lambda: None, stops=0)

    def read_aloud(image, npc_name=None, search=True, wanted=lambda: True):
        state.looks.append((npc_name, search))
        state.on_look()
        spoken = state.found and wanted()
        if spoken:
            state.spoken.append(npc_name)
        return types.SimpleNamespace(window_found=state.found, text="text" if state.found else "", spoken=spoken)

    def stop():
        state.stops += 1

    narrator = types.SimpleNamespace(read_aloud=read_aloud, stop=stop)
    threads = []

    def start(mode="retail", keys=Keys("f7", "f12", True)):
        listening = threading.Event()
        real = modes.listen
        monkeypatch.setattr(modes, "listen", lambda actions: (real(actions), listening.set())[0])
        state.session = modes.Session(mode, narrator, keys, log)
        state.thread = threading.Thread(target=state.session.run, daemon=True)
        state.thread.start()
        threads.append(state)
        assert listening.wait(5)
        return state

    yield start
    for running in threads:
        running.session.stop()
        running.thread.join(5)
        assert not running.thread.is_alive()


class TestOneRoutine:
    @pytest.mark.parametrize("mode", ["retail", "echoes", "static"])
    def test_every_mode_can_be_stopped(self, session, mode):
        running = session(mode, Keys("f7", "f12", mode == "retail"))
        assert running.thread.is_alive()

        running.session.stop()
        running.thread.join(2)

        assert not running.thread.is_alive()
        press_key(Key.f7)
        assert running.looks == []

    def test_a_newer_npc_stops_the_search_for_the_window(self, session):
        running = session()
        running.on_look = lambda: running.session._npc_clicked("Dori") if len(running.looks) == 1 else None
        running.session._npc_clicked("Negesúr")
        assert wait_until(lambda: len(running.looks) >= 2, timeout=5)
        assert [name for name, _ in running.looks[:2]] == ["Negesúr", "Dori"]

    def test_the_read_key_stops_the_search_and_reads_now(self, session):
        running = session()
        running.on_look = lambda: press_key(Key.f7) if len(running.looks) == 1 else None
        running.session._npc_clicked("Negesúr")
        assert wait_until(lambda: len(running.looks) >= 2, timeout=5)
        assert not wait_until(lambda: len(running.looks) > 2, timeout=1.2)

    def test_the_stop_key_stops_the_search(self, session):
        running = session()
        running.on_look = lambda: press_key(Key.f12)
        running.session._npc_clicked("Negesúr")
        assert wait_until(lambda: running.stops, timeout=5)
        assert not wait_until(lambda: len(running.looks) > 1, timeout=1.2)

    def test_a_newer_npc_during_the_recognition_is_read_instead(self, session):
        running = session()
        running.found = True
        running.on_look = lambda: running.session._npc_clicked("Dori") if len(running.looks) == 1 else None
        running.session._npc_clicked("Negesúr")
        assert wait_until(lambda: running.spoken, timeout=5)
        assert running.spoken == ["Dori"]

    def test_a_second_click_on_the_same_npc_during_the_recognition_is_not_lost(self, session):
        running = session()
        running.found = True
        running.on_look = lambda: running.session._npc_clicked("Dori") if len(running.looks) == 1 else None
        running.session._npc_clicked("Dori")
        assert wait_until(lambda: running.spoken == ["Dori"], timeout=5)

    @pytest.mark.parametrize("start", ["key", "npc"])
    def test_the_stop_key_during_the_recognition_keeps_it_silent(self, session, start):
        running = session()
        running.found = True
        running.on_look = lambda: press_key(Key.f12)
        press_key(Key.f7) if start == "key" else running.session._npc_clicked("Dori")
        assert wait_until(lambda: running.stops, timeout=5)
        assert not wait_until(lambda: running.spoken or len(running.looks) > 1, timeout=1.2)

    def test_the_read_key_works_right_after_the_stop_key(self, session):
        running = session()
        running.found = True
        press_key(Key.f12)
        press_key(Key.f7)
        assert wait_until(lambda: running.spoken, timeout=5)

    def test_the_same_npc_does_not_start_again_right_after_the_stop_key(self, session, caplog):
        """A plugin before version 0.2 writes the name again when the player clicks away."""
        running = session()
        running.on_look = lambda: press_key(Key.f12)
        running.session._npc_clicked("Dori")
        assert wait_until(lambda: running.stops, timeout=5)
        running.session._npc_clicked("Dori")
        assert wait_until(lambda: "Skipping stale trigger" in caplog.text, timeout=5)
        assert len(running.looks) == 1

    def test_one_slow_search_for_each_click(self, session, monkeypatch):
        monkeypatch.setattr(modes.Session, "_pause", lambda self, seconds: not self._interrupted())
        running = session()
        running.session._npc_clicked("Negesúr")
        assert wait_until(lambda: len(running.looks) == 10, timeout=5)
        assert [search for _, search in running.looks].count(True) == 1

    @pytest.mark.parametrize("mode", ["retail", "echoes", "static"])
    def test_goes_on_after_a_reading_that_failed(self, session, caplog, mode):
        running = session(mode, Keys("f7", "f12", mode == "retail"))
        running.found = True

        def fail():
            if len(running.looks) == 1:
                raise RuntimeError("no screen")

        running.on_look = fail
        press_key(Key.f7)
        assert wait_until(lambda: "no screen" in caplog.text, timeout=5)
        press_key(Key.f7)
        assert wait_until(lambda: len(running.looks) == 2, timeout=5)

    def test_only_the_newest_trigger_waits_during_speech(self, session):
        running = session("static", Keys("f7", "f12", False))
        speaking, silent = threading.Event(), threading.Event()

        def speak():
            speaking.set()
            silent.wait(5)

        running.on_look = speak
        press_key(Key.f7)
        assert speaking.wait(5)
        for _ in range(3):
            press_key(Key.f7)
        silent.set()
        assert wait_until(lambda: len(running.looks) == 2, timeout=5)
        assert not wait_until(lambda: len(running.looks) > 2, timeout=0.6)


@pytest.mark.parametrize("calibrated", [True, False])
def test_static_without_a_box_tells_to_calibrate(app, capsys, calibrated):
    if calibrated:
        update_config(LHAN_GARAN_BOX)
    app.start("--mode", "static")
    assert ("You have not drawn a box yet" in capsys.readouterr().out) is not calibrated
