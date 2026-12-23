"""Faults from docs/2.0/AUDIT.md that are not fixed yet.

Each test states the right behaviour and is expected to fail. The ticket that fixes the fault removes
the mark and moves the test to the file of its subject. Some faults are marked in those files already:
B11 and B12 in test_starting_modes.py, D1 and D2 in test_installer_update.py.

No test here:
- A1 to A4 and A7: they happen while installing packages or in start scripts. Tickets #15 and #16.
- B9: overstated. D5: fixed by conftest.py. E1 to E10: structure, not behaviour.
"""

import sys
import threading
import types
from pathlib import Path

import cv2
import numpy as np
import pytest

from tests.driver import (
    FakeScreen,
    fault,
)


@pytest.fixture
def picture_reader(reader, database, monkeypatch):
    """Reads a screenshot aloud with the real recognition and database. Returns the spoken text."""
    from khazad.app.narrator import NarratorEngine

    def read(picture, mode="retail"):
        image = cv2.imread(str(picture)) if isinstance(picture, Path) else picture
        FakeScreen(monkeypatch).show(image)
        engine = NarratorEngine(database, reader.voice, mode=mode)
        engine.read_aloud(image, "Dori" if mode == "retail" else None)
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


# --- B. Wrong or missing speech ---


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
