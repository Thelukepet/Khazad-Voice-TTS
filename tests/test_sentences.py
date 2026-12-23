"""Splitting text into sentences, also without the NLTK data."""

import threading

import pytest

from khazad.reading import sentences
from khazad.reading.sentences import split_sentences


@pytest.fixture
def no_sentence_data(monkeypatch):
    """No sentence data on this machine. Gives the list of downloads that were tried."""
    import nltk.tokenize

    tried = []
    monkeypatch.setattr("nltk.data.path", [])
    monkeypatch.setattr("nltk.download", lambda name, **kwargs: tried.append(name))
    monkeypatch.setattr(sentences, "_download", None)
    # The tokenizer is remembered after the first use
    nltk.tokenize._get_punkt_tokenizer.cache_clear()
    yield tried
    nltk.tokenize._get_punkt_tokenizer.cache_clear()


def test_reads_without_sentence_data(reader, no_sentence_data):
    reader.read("One.", "Two.")
    assert reader.speaker.text == "One. Two."


def test_the_download_is_tried_once(no_sentence_data):
    split_sentences("One. Two.")
    split_sentences("One. Two.")
    assert no_sentence_data == ["punkt_tab"]


def test_a_slow_download_does_not_block_reading(no_sentence_data, monkeypatch):
    forever = threading.Event()
    monkeypatch.setattr("nltk.download", lambda *args, **kwargs: forever.wait(30))
    monkeypatch.setattr(sentences, "DOWNLOAD_WAIT", 0.05)
    assert split_sentences("One. Two.") == ["One.", "Two."]
    forever.set()


def test_the_simple_rule_splits_after_quotes(no_sentence_data):
    text = "'Is it you? Yes!' She nods. 'Go to Dale... it is far.'"
    assert split_sentences(text) == ["'Is it you?", "Yes!'", "She nods.", "'Go to Dale... it is far.'"]


def test_a_loose_mark_stays_with_its_sentence():
    assert split_sentences("Thorin wants everyone there!!") == ["Thorin wants everyone there!!"]
