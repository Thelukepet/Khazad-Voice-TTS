"""Each mode, from a trigger and a real screenshot to the spoken text.

The expected sentences are what the screenshots show.
"""

import json

import numpy as np
import pytest

from khazad.screen.static_calibration import update_config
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
    assert app.screen.grabs == 3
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
        assert "Capture failed. Check calibration." in "".join(printed)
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
        # The rest of the three attempts may still see the window, else a new click does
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
