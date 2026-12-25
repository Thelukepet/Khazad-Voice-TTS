"""Splitting text into sentences, also without the NLTK data."""

import shutil
import threading
from pathlib import Path

import pytest

from khazad.reading import sentences
from khazad.reading.sentences import split_sentences
from khazad.settings.config import ConfigManager


@pytest.fixture
def no_sentence_data(monkeypatch):
    """No sentence data on this machine. Gives the list of downloads that were tried."""
    import nltk.tokenize

    tried = []
    monkeypatch.setattr("nltk.data.path", [])
    shutil.rmtree(ConfigManager().USER_DATA_DIR / "nltk_data", ignore_errors=True)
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


def test_the_installer_hears_that_the_download_failed(no_sentence_data, monkeypatch):
    monkeypatch.setattr(sentences, "DOWNLOAD_WAIT", 10)  # Put back after the test

    assert not sentences.prepare()


def test_a_slow_download_does_not_block_reading(no_sentence_data, monkeypatch):
    forever = threading.Event()
    monkeypatch.setattr("nltk.download", lambda *args, **kwargs: forever.wait(30))
    monkeypatch.setattr(sentences, "DOWNLOAD_WAIT", 0.05)
    assert split_sentences("One. Two.") == ["One.", "Two."]
    forever.set()


def test_a_broken_file_is_replaced_by_a_new_download(no_sentence_data, monkeypatch, tmp_path):
    """An older download that was cut off must not stop every reading."""
    broken = tmp_path / "tokenizers" / "punkt_tab.zip"
    broken.parent.mkdir()
    broken.write_bytes(b"PK half a file")
    monkeypatch.setattr("nltk.data.path", [str(tmp_path)])
    assert split_sentences("One. Two.") == ["One.", "Two."]

    def download(name, download_dir, **kwargs):
        shutil.copytree(real, Path(download_dir) / "tokenizers" / "punkt_tab")
        return True

    real = tmp_path / "real"
    (real / "english").mkdir(parents=True)
    monkeypatch.setattr("nltk.download", download)
    monkeypatch.setattr(sentences, "_download", None)
    split_sentences("One. Two.")
    assert (ConfigManager().USER_DATA_DIR / "nltk_data" / "tokenizers" / "punkt_tab" / "english").is_dir()


def test_a_cut_off_download_leaves_nothing_behind(no_sentence_data, monkeypatch):
    def cut_off(name, download_dir, **kwargs):
        (Path(download_dir) / "punkt_tab.zip").write_bytes(b"PK half")
        raise OSError("connection lost")

    monkeypatch.setattr("nltk.download", cut_off)
    assert split_sentences("One. Two.") == ["One.", "Two."]
    assert not list((ConfigManager().USER_DATA_DIR / "nltk_data").rglob("*.zip"))


def test_the_simple_rule_splits_after_quotes(no_sentence_data):
    text = "'Is it you? Yes!' She nods. 'Go to Dale... it is far.'"
    assert split_sentences(text) == ["'Is it you?", "Yes!'", "She nods.", "'Go to Dale... it is far.'"]


def test_a_loose_mark_stays_with_its_sentence():
    assert split_sentences("Thorin wants everyone there!!") == ["Thorin wants everyone there!!"]
