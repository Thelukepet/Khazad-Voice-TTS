"""Following Script.log: which names are reported, and how often the file is looked at."""

import os
import threading
import time
import types

import pytest

from khazad.triggers import script_log
from tests.driver import Clock, wait_until


class CountingClock(Clock):
    """Real waits, that are counted. Each wait is one look at the file."""

    def __init__(self):
        super().__init__()
        self.waits = 0

    def sleep(self, seconds: float) -> None:
        self.waits += 1
        time.sleep(seconds)
        if self.closed:
            raise SystemExit


@pytest.fixture
def watch(tmp_path, monkeypatch):
    """Start watching a Script.log with ``watch(text)``, or one that is not there yet with ``watch(None)``.

    ``names`` are the names that were reported.
    """
    clock = CountingClock()
    monkeypatch.setattr(script_log, "time", clock)
    monkeypatch.setattr(threading, "excepthook", lambda args: None)  # SystemExit is how the watcher ends
    state = types.SimpleNamespace(log=tmp_path / "Script.log", names=[], clock=clock, on_name=lambda name: None)
    threads = []

    def add(text):
        with open(state.log, "ab") as f:
            f.write(text.encode() if isinstance(text, str) else text)

    def looks(times=3):
        """Wait until the file was looked at a few times more."""
        goal = clock.waits + times
        assert wait_until(lambda: clock.waits >= goal)

    def report(name):
        state.names.append(name)
        state.on_name(name)

    def start(text="Bilbo\nBalin\nDwalin\n"):
        if text is not None:
            state.log.write_text(text, encoding="utf-8")
        ready = threading.Event()
        thread = threading.Thread(target=script_log.watch_npc_file, args=(report, state.log, ready), daemon=True)
        thread.start()
        threads.append(thread)
        assert ready.wait(5)
        return state

    state.add, state.looks = add, looks
    yield start
    clock.closed = True
    for thread in threads:
        thread.join(5)
        assert not thread.is_alive()


def reported(watched, *names):
    return wait_until(lambda: len(watched.names) >= len(names), timeout=3) and watched.names == list(names)


def test_reports_new_names_only(watch):
    watched = watch()
    watched.add("\n  Óin  \n")
    assert reported(watched, "Óin")
    watched.add("Glóin\n")
    assert reported(watched, "Óin", "Glóin")


def test_rests_between_looks(watch):
    watched = watch()
    start = watched.clock.waits
    time.sleep(1)
    assert 3 <= watched.clock.waits - start <= 6


def test_names_that_arrive_together_are_reduced_to_the_newest(watch):
    watched = watch()
    watched.add("Glóin\nÓin\nOri\n")
    watched.looks()
    assert watched.names == ["Ori"]


def test_names_that_arrive_during_speech_are_reduced_to_the_newest(watch):
    watched = watch()
    speaking, silent = threading.Event(), threading.Event()

    def speak(name):
        speaking.set()
        silent.wait(5)

    watched.on_name = speak
    watched.add("Dori\n")
    assert speaking.wait(3)
    for name in ("Nori\n", "Ori\n", "Bifur\n"):
        watched.add(name)
    silent.set()
    assert reported(watched, "Dori", "Bifur")


def test_follows_a_log_that_was_cleared(watch):
    watched = watch()
    watched.log.write_text("")
    watched.looks()
    watched.add("Ori\n")
    assert reported(watched, "Ori")


def test_follows_a_log_that_became_shorter_between_two_looks(watch):
    watched = watch()
    watched.log.write_text("Ori\n")
    assert reported(watched, "Ori")


@pytest.mark.parametrize("new", ["Bifur\nBofur\nBombur\n", "Bifur\nBofur\nNori\nBombur\n"], ids=["as long", "longer"])
def test_follows_a_log_that_was_replaced(watch, new):
    watched = watch("Bilbo\nBalin\nDwalin\n")
    other = watched.log.with_name("new.log")
    other.write_text(new)
    os.replace(other, watched.log)
    assert reported(watched, "Bombur")


def test_follows_a_log_that_was_removed_and_made_again(watch):
    watched = watch()
    watched.log.unlink()
    watched.looks()
    assert watched.names == []
    watched.add("Ori\n")
    assert reported(watched, "Ori")


def test_a_log_that_was_away_for_a_moment_does_not_repeat_old_names(watch):
    watched = watch()
    away = watched.log.with_name("away.log")
    watched.log.rename(away)
    watched.looks()
    away.rename(watched.log)
    watched.looks()
    assert watched.names == []
    watched.add("Ori\n")
    assert reported(watched, "Ori")


def test_the_first_name_in_a_log_that_did_not_exist_yet_is_reported(watch, caplog):
    watched = watch(None)
    watched.looks()
    watched.add("Ori\n")
    assert reported(watched, "Ori")
    assert caplog.text.count("does not exist yet") == 1


def test_a_half_written_name_waits_for_the_rest(watch):
    watched = watch()
    name = "Glóin\n".encode()
    watched.add(name[:3])  # Half of the letter ó
    watched.looks(1)
    watched.add(name[3:])
    assert reported(watched, "Glóin")


def test_a_last_line_without_a_line_end_is_reported_once(watch):
    watched = watch()
    watched.add("Ori")
    assert reported(watched, "Ori")
    watched.add("\nNori")
    assert reported(watched, "Ori", "Nori")
    watched.looks()
    assert watched.names == ["Ori", "Nori"]


def test_unmarked_lines_count_until_the_first_marked_line(watch):
    watched = watch()
    watched.add("Dori\n")
    assert reported(watched, "Dori")
    watched.add("KhazadNPC: Nori\n")
    assert reported(watched, "Dori", "Nori")
    watched.add("[Trade] Bifur: selling a sword\n")
    watched.looks()
    watched.add("KhazadNPC: Ori\nan error of another plugin\n")
    assert reported(watched, "Dori", "Nori", "Ori")


def test_goes_on_after_a_reading_that_failed(watch, caplog):
    watched = watch()

    def fail(name):
        raise RuntimeError("no screen")

    watched.on_name = fail
    watched.add("Dori\n")
    assert reported(watched, "Dori")
    watched.add("Ori\n")
    assert reported(watched, "Dori", "Ori")
    assert "no screen" in caplog.text


def test_a_log_that_cannot_be_read_is_mentioned_once_and_followed_later(watch, monkeypatch, caplog):
    watched = watch()

    def locked(*args, **kwargs):
        raise PermissionError("in use")

    monkeypatch.setattr(script_log, "open", locked, raising=False)
    watched.add("Ori\n")
    watched.looks(4)
    monkeypatch.delattr(script_log, "open")
    assert reported(watched, "Ori")
    assert caplog.text.count("in use") == 1


def test_old_names_do_not_count_when_the_log_could_not_be_read_at_the_start(watch, monkeypatch):
    def locked(*args, **kwargs):
        raise PermissionError("in use")

    monkeypatch.setattr(script_log, "open", locked, raising=False)
    watched = watch("Bilbo\nBalin\n")
    monkeypatch.delattr(script_log, "open")
    watched.looks()
    watched.add("Ori\n")
    assert reported(watched, "Ori")
