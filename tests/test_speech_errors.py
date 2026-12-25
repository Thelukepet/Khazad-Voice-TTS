"""When making or playing speech fails: the player is told why, and the program goes on."""

import sys
import threading
import types

import numpy as np
import pytest

from khazad.app import modes
from khazad.lab import guided_setup
from khazad.speech.base import explain
from khazad.speech.engines import get_tts_backend
from khazad.speech.speaker import LONGEST_WAIT
from tests.driver import LHAN_GARAN, Key, needs_tesseract, press_key, wait_until

SILENCE = np.array([], dtype=np.float32)


def errors(caplog) -> list:
    return [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]


def read_with_limit(reader, *sentences, **options) -> bool:
    """Read in a thread. False when the program hangs."""
    reading = threading.Thread(target=reader.read, args=sentences, kwargs=options, daemon=True)
    reading.start()
    reading.join(5)
    ended = not reading.is_alive()
    if not ended:
        reader.engine.stop()
    return ended


def fail_on(*texts):
    def before(text):
        if text in texts:
            raise RuntimeError("out of memory")

    return before


@pytest.fixture
def silent_on(reader):
    """Makes the voice engine give no sound for the given sentences."""

    def silent(*texts, audio=SILENCE):
        speak = reader.voice.generate
        reader.voice.generate = lambda text, voice: audio if text in texts else speak(text, voice)

    return silent


class TestOneSentence:
    def test_the_next_sentence_is_spoken_after_an_error(self, reader, caplog):
        reader.voice.before_generate = fail_on("One.")
        assert read_with_limit(reader, "One.", "Two.")
        assert reader.speaker.text == "Two."
        (message,) = errors(caplog)
        assert "One." in message and "out of memory" in message

    @pytest.mark.parametrize("audio", [SILENCE, np.zeros(100, dtype=np.float32), None], ids=["empty", "zeros", "none"])
    def test_no_sound_counts_as_an_error(self, reader, silent_on, caplog, audio):
        silent_on("One.", audio=audio)
        assert read_with_limit(reader, "One.", "Two.")
        assert reader.speaker.text == "Two."
        (message,) = errors(caplog)
        assert "One." in message and "no sound" in message

    def test_a_loose_mark_at_the_start_is_not_an_error(self, reader, silent_on, caplog):
        silent_on("!")
        assert read_with_limit(reader, "!", "One.")
        assert reader.speaker.text == "One."
        assert errors(caplog) == []

    def test_speakers_that_fail_give_a_message(self, reader, monkeypatch, caplog):
        def play(audio, samplerate):
            raise OSError("no output device")

        monkeypatch.setattr("sounddevice.play", play)
        assert read_with_limit(reader, "One.", "Two.")
        assert len(errors(caplog)) == 2
        assert all("no output device" in message for message in errors(caplog))

    def test_omnivoice_goes_on_too(self, reader, caplog):
        reader.voice.backend_id = "omnivoice"
        reader.voice.before_generate = fail_on("One. Two.")
        assert read_with_limit(reader, "One.", "Two.", "Three.")
        assert reader.speaker.text == "Three."


class TestThreeInARow:
    def test_stop_this_reading(self, reader, caplog):
        reader.voice.before_generate = fail_on("Two.", "Three.", "Four.")
        assert read_with_limit(reader, "One.", "Two.", "Three.", "Four.", "Five.")
        assert reader.speaker.text == "One."
        assert "skipped" in errors(caplog)[-1]

    def test_the_next_reading_works(self, reader):
        reader.voice.before_generate = fail_on("One.", "Two.", "Three.")
        assert read_with_limit(reader, "One.", "Two.", "Three.", "Four.")
        assert read_with_limit(reader, "Five.")
        assert reader.speaker.text == "Five."

    def test_a_good_sentence_between_them_starts_the_count_again(self, reader):
        reader.voice.before_generate = fail_on("One.", "Two.", "Four.", "Five.")
        assert read_with_limit(reader, "One.", "Two.", "Three.", "Four.", "Five.", "Six.")
        assert reader.speaker.text == "Three. Six."


class TestAnEngineThatHangs:
    @pytest.fixture
    def hanging(self, reader):
        """The voice engine hangs on the first sentence until ``go_on`` is set."""
        making, go_on = threading.Event(), threading.Event()

        def hang(text):
            if text == "One.":
                making.set()
                go_on.wait(20)

        reader.voice.before_generate = hang
        reading = threading.Thread(target=reader.read, args=("One.", "Two."), daemon=True)
        reading.start()
        assert making.wait(5)
        yield types.SimpleNamespace(reading=reading, go_on=go_on)
        go_on.set()

    def test_a_slow_sentence_is_waited_for(self, reader, hanging):
        reader.clock.advance(LONGEST_WAIT - 10)
        hanging.reading.join(0.6)
        assert hanging.reading.is_alive()
        hanging.go_on.set()
        hanging.reading.join(5)
        assert reader.speaker.text == "One. Two."

    def test_the_reading_ends_with_a_message(self, reader, hanging, caplog):
        reader.clock.advance(LONGEST_WAIT + 1)
        hanging.reading.join(5)
        assert not hanging.reading.is_alive()
        assert "Start Khazad again" in errors(caplog)[-1]

    def test_later_readings_do_not_wait_again(self, reader, hanging, caplog):
        reader.clock.advance(LONGEST_WAIT + 1)
        hanging.reading.join(5)
        caplog.clear()
        assert read_with_limit(reader, "Three.")
        assert len(errors(caplog)) == 1
        assert reader.speaker.text == ""

    def test_speech_works_again_when_the_engine_comes_back(self, reader, hanging):
        reader.clock.advance(LONGEST_WAIT + 1)
        hanging.reading.join(5)
        hanging.go_on.set()
        assert read_with_limit(reader, "Three.")
        assert reader.speaker.text == "Three."


@needs_tesseract
def test_the_app_waits_for_the_next_trigger_after_errors(app, caplog):
    def fail(text):
        raise RuntimeError("out of memory")

    caplog.set_level("INFO")
    app.voice.before_generate = fail
    app.screen.show(LHAN_GARAN)
    app.start("--mode", "retail")
    app.click_npc("Lhan Garan")
    assert wait_until(lambda: "Playback ended" in caplog.text)
    assert "out of memory" in caplog.text

    app.voice.before_generate = lambda text: None
    app.clock.advance(10)
    app.click_npc("Lhan Garan")
    assert wait_until(lambda: app.speaker.heard)
    press_key(Key.f12)
    assert app.running


# --- Starting the voice engine ---


@pytest.fixture
def packages(monkeypatch):
    """Stand-ins for the packages of both engines. Change them to let a start fail."""

    class Tensor:
        pass

    class Kokoro:
        def __init__(self, lang_code, device):
            fake.start_kokoro()

        def __call__(self, *args, **kwargs):
            return []

    class OmniVoice:
        @staticmethod
        def from_pretrained(*args, **kwargs):
            fake.start_omnivoice()
            return types.SimpleNamespace(generate=lambda **said: fake.speak(**said))

    fake = types.SimpleNamespace(
        start_kokoro=lambda: None,
        start_omnivoice=lambda: None,
        speak=lambda **said: [np.ones(10, dtype=np.float32)],
        has_gpu=True,
        has_language_model=True,
        torch=types.SimpleNamespace(
            float16="float16",
            Tensor=Tensor,
            jit=types.SimpleNamespace(),
            cuda=types.SimpleNamespace(is_available=lambda: fake.has_gpu),
        ),
    )
    monkeypatch.setitem(sys.modules, "torch", fake.torch)
    spacy = types.SimpleNamespace(util=types.SimpleNamespace(is_package=lambda name: fake.has_language_model))
    monkeypatch.setitem(sys.modules, "spacy", spacy)
    monkeypatch.setitem(sys.modules, "kokoro", types.SimpleNamespace(KPipeline=Kokoro))
    monkeypatch.setitem(sys.modules, "omnivoice", types.SimpleNamespace(OmniVoice=OmniVoice))
    for engine in ("khazad.speech.kokoro", "khazad.speech.omnivoice"):
        monkeypatch.delitem(sys.modules, engine, raising=False)
    yield fake
    for engine in ("khazad.speech.kokoro", "khazad.speech.omnivoice"):
        sys.modules.pop(engine, None)


def stop_with(error):
    def stop(*args, **kwargs):
        raise error

    return stop


class TestStartingKokoro:
    # What spaCy does without pip, and without internet
    @pytest.mark.parametrize("error", [SystemExit(1), ConnectionError("no internet")])
    def test_a_missing_language_model_tells_how_to_repair_it(self, packages, error):
        packages.has_language_model = False
        packages.start_kokoro = stop_with(error)
        with pytest.raises(RuntimeError) as stopped:
            get_tts_backend("cpu")
        message = str(stopped.value)
        assert "language model" in message
        assert f'"{sys.executable}" -m pip install https://' in message

    def test_another_error_is_not_blamed_on_the_language_model(self, packages):
        packages.start_kokoro = stop_with(RuntimeError("disk full"))
        with pytest.raises(RuntimeError, match="disk full"):
            get_tts_backend("cpu")

    def test_newer_torch_gets_a_stand_in_for_script(self, packages):
        get_tts_backend("cpu")

        @packages.torch.jit.script
        def double(x):
            return 2 * x

        assert double(4) == 8

    def test_the_script_function_of_older_torch_stays(self, packages):
        packages.torch.jit.script = original = object()
        get_tts_backend("cpu")
        assert packages.torch.jit.script is original


class TestStartingOmniVoice:
    def test_it_speaks_when_it_starts(self, packages):
        engine = get_tts_backend("gpu")
        assert engine.backend_id == "omnivoice"
        assert engine.notice == ""

    @pytest.mark.parametrize("error", [RuntimeError("CUDA out of memory"), SystemExit(1)])
    def test_kokoro_takes_over_when_it_cannot_load(self, packages, error):
        packages.start_omnivoice = stop_with(error)
        engine = get_tts_backend("gpu")
        assert engine.backend_id == "kokoro"
        assert "Kokoro" in engine.notice and explain(error) in engine.notice

    def test_kokoro_takes_over_when_it_cannot_speak(self, packages):
        packages.speak = stop_with(RuntimeError("no kernel image"))
        engine = get_tts_backend("gpu")
        assert engine.backend_id == "kokoro"
        assert "no kernel image" in engine.notice

    def test_kokoro_takes_over_when_it_makes_no_sound(self, packages):
        packages.speak = lambda **said: [np.zeros(10, dtype=np.float32)]
        engine = get_tts_backend("gpu")
        assert engine.backend_id == "kokoro"
        assert "no sound" in engine.notice

    def test_kokoro_takes_over_without_recordings(self, packages, monkeypatch):
        monkeypatch.setattr("khazad.voices.library.load_all_voices", lambda: {"narrator": []})
        engine = get_tts_backend("gpu")
        assert engine.backend_id == "kokoro"
        assert "no voice recordings" in engine.notice

    def test_one_broken_recording_does_not_stop_it(self, packages):
        def speak(ref_audio, **said):
            if "narrator" in ref_audio:
                raise RuntimeError("broken recording")
            return [np.ones(10, dtype=np.float32)]

        packages.speak = speak
        assert get_tts_backend("gpu").backend_id == "omnivoice"

    def test_without_a_gpu_it_warns_that_it_is_slow(self, packages):
        packages.has_gpu = False
        engine = get_tts_backend("gpu")
        assert engine.backend_id == "omnivoice"
        assert "slow" in engine.notice

    def test_errors_reach_the_speaker(self, packages):
        engine = get_tts_backend("gpu")
        packages.speak = stop_with(RuntimeError("CUDA error"))
        with pytest.raises(RuntimeError, match="CUDA error"):
            engine.generate("Well met.", "narrator|0")
        with pytest.raises(ValueError, match="dwarf_male|999"):
            engine.generate("Well met.", "dwarf_male|999")


class TestTheStartOfAMode:
    def test_voice_lab_refuses_silence(self, reader, monkeypatch):
        reader.voice.generate = lambda text, voice: np.zeros(100, dtype=np.float32)
        monkeypatch.setattr(guided_setup, "_BACKENDS", {"cpu": reader.voice})
        with pytest.raises(RuntimeError, match="no audio"):
            guided_setup.generate_snippet("Well met.", "cpu", "Male Dwarf")

    def test_the_player_is_told_that_kokoro_took_over(self, app, capsys):
        app.voice.notice = "OmniVoice (GPU) could not start"
        app.start("--mode", "retail")
        assert "OmniVoice (GPU) could not start" in capsys.readouterr().out

    def test_voice_lab_tells_it_too(self, packages, monkeypatch):
        monkeypatch.setattr(guided_setup, "_BACKENDS", {})
        monkeypatch.setattr(guided_setup, "_get_db", lambda: None)
        packages.start_omnivoice = stop_with(RuntimeError("CUDA out of memory"))
        assert "CUDA out of memory" in guided_setup.resolve_voice("", "gpu")["notice"]

    @pytest.mark.parametrize(
        "error, told",
        [
            (RuntimeError("no language model"), "no language model"),
            (ModuleNotFoundError("No module named 'kokoro'"), "Run the installer again"),
            (SystemExit(1), "a package closed the program"),
        ],
    )
    def test_a_voice_engine_that_cannot_start_gives_a_message(self, monkeypatch, caplog, error, told):
        waited = []
        monkeypatch.setattr(modes, "NPCDatabaseSQLite", lambda: None)
        monkeypatch.setattr(modes, "get_tts_backend", stop_with(error))
        monkeypatch.setattr("builtins.input", waited.append)
        with pytest.raises(SystemExit):
            modes.start_mode("retail", "cpu")
        assert told in errors(caplog)[-1]
        assert waited  # The window stays open


def test_an_error_without_a_text_is_named():
    assert explain(MemoryError()) == "MemoryError"
