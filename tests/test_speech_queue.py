"""Making and playing speech: order, voices, volume and the stop key."""

import threading

import pytest

from tests.driver import wait_until


def test_sentences_are_spoken_in_order_with_the_voice_of_the_npc(reader):
    reader.read("Well met.", "The road is long.", "Farewell.")

    assert reader.speaker.heard == [
        ("Well met.", "Male Dwarf"),
        ("The road is long.", "Male Dwarf"),
        ("Farewell.", "Male Dwarf"),
    ]


def test_an_unknown_npc_is_read_by_the_narrator(reader):
    reader.read("Well met.", npc="Nobody")
    assert reader.speaker.voices == {"narrator"}


def test_voice_mix_gives_text_outside_quotes_to_the_narrator(reader):
    reader.read("'Well met.", "Sit down.'", "He points at a chair.", voice_mix=True)

    assert reader.speaker.heard == [
        ("'Well met.", "Male Dwarf"),
        ("Sit down.'", "Male Dwarf"),
        ("He points at a chair.", "narrator"),
    ]


@pytest.mark.parametrize("size, clips", [(1, ["One.", "Two.", "Three."]), (2, ["One. Two.", "Three."])])
def test_omnivoice_makes_several_sentences_at_once(reader, restart, size, clips):
    reader.voice.backend_id = "omnivoice"
    restart().config.set("TTSSettings", "omnivoice_chunk_size", str(size))

    reader.read("One.", "Two.", "Three.")

    assert [text for text, _ in reader.speaker.heard] == clips


def test_speech_starts_while_later_sentences_are_still_being_made(reader):
    second_may_start = threading.Event()
    reader.voice.before_generate = (
        lambda text: second_may_start.wait(10) if text == "Two." else None
    )
    reading = threading.Thread(target=reader.read, args=("One.", "Two."), daemon=True)
    reading.start()

    assert wait_until(lambda: reader.speaker.text == "One.")
    second_may_start.set()

    reading.join(10)
    assert reader.speaker.text == "One. Two."


@pytest.mark.parametrize(
    "engine, setting", [("kokoro", "default_volume"), ("omnivoice", "omnivoice_volume")]
)
def test_each_engine_has_its_own_volume(reader, restart, engine, setting):
    reader.voice.backend_id = engine
    settings = restart()
    settings.config.set("TTSSettings", setting, "0.2")
    reader.read("One.")
    settings.config.set("TTSSettings", setting, "0.6")
    reader.read("One.")

    quiet, loud = reader.speaker.loudness
    assert loud == pytest.approx(3 * quiet, rel=0.01)


def test_the_default_volume_is_lower_for_kokoro(reader):
    # Speech is levelled to -20 dB, a tenth of full volume, before the volume setting
    reader.read("One.")
    assert reader.speaker.loudness == [pytest.approx(0.1 * 0.4, rel=0.01)]


class TestStop:
    @pytest.fixture
    def stopped(self, reader):
        """Long speech, stopped during the first sentence."""
        reader.voice.seconds = 60
        reading = threading.Thread(target=reader.read, args=("One.", "Two."), daemon=True)
        reading.start()
        assert wait_until(lambda: len(reader.voice.made) == 2 and reader.speaker.heard)
        reader.engine.stop()
        reading.join(5)
        assert not reading.is_alive()
        reader.voice.seconds = 0
        return reader

    def test_ends_the_sound_and_drops_the_rest(self, stopped):
        assert stopped.speaker.text == "One."
        assert stopped.speaker.stops >= 1

    def test_reading_works_again_after_that(self, stopped):
        stopped.read("Three.")
        assert stopped.speaker.text == "One. Three."

    def test_a_sentence_that_was_being_made_is_not_heard_in_the_next_speech(self, reader):
        making, go_on = threading.Event(), threading.Event()

        def slow(text):
            if text == "Old.":
                making.set()
                go_on.wait(5)

        reader.voice.before_generate = slow
        first = threading.Thread(target=reader.read, args=("Old.", "Older."), daemon=True)
        first.start()
        assert making.wait(5)
        reader.engine.stop()
        first.join(5)

        second = threading.Thread(target=reader.read, args=("New.",), daemon=True)
        second.start()
        go_on.set()
        second.join(5)

        assert reader.speaker.text == "New."
