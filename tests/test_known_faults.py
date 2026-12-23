"""Faults from docs/2.0/AUDIT.md that are not fixed yet.

Each test states the right behaviour and is expected to fail. The ticket that fixes the fault removes
the mark and moves the test to the file of its subject. D1 and D2 are marked in test_installer_update.py.

No test here:
- A1 to A4 and A7: they happen while installing packages or in start scripts. Tickets #15 and #16.
- B9: overstated. B14: waits for a decision by Luke. D5: fixed by conftest.py. E1 to E10: structure, not behaviour.
"""

import threading

import numpy as np
import pytest

from tests.driver import fault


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
