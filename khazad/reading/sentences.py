"""Splits text into sentences."""

import re
import shutil
import tempfile
import threading
import zipfile
from pathlib import Path
from typing import List

import nltk

from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("SENTENCES")

# How long the first reading waits for the download, in seconds
DOWNLOAD_WAIT = 10

# What NLTK raises when the data is missing or damaged
_NO_DATA = (LookupError, OSError, ValueError, zipfile.BadZipFile)

_download = None


def split_sentences(text: str) -> List[str]:
    """Split text into sentences. A loose mark, such as the last one of ``there!!``, stays with the sentence before."""
    sentences: List[str] = []
    for part in _split(text):
        if sentences and not re.search(r"\w", part):
            sentences[-1] += part
        else:
            sentences.append(part)
    return sentences


def _split(text: str) -> List[str]:
    """Split with the sentence data of NLTK, or with a simple rule when that cannot be had."""
    folder = str(_data_folder())
    if folder not in nltk.data.path:
        nltk.data.path.insert(0, folder)
    try:
        return nltk.sent_tokenize(text)
    except _NO_DATA:
        _fetch_sentence_data()
    try:
        return nltk.sent_tokenize(text)
    except _NO_DATA:
        log.warning("Sentences are split with a simple rule, because the sentence data is missing.")
        return _split_simply(text)


def prepare(wait: int = 120) -> bool:
    """For the installer: download the sentence data now, with more time than reading has. Tells whether it is there."""
    global DOWNLOAD_WAIT
    DOWNLOAD_WAIT = wait
    split_sentences("One. Two.")
    try:
        nltk.data.find("tokenizers/punkt_tab")
    except LookupError:
        return False
    return True


def _data_folder() -> Path:
    return ConfigManager().USER_DATA_DIR / "nltk_data"


def _fetch_sentence_data() -> None:
    """Download the sentence data, once per start of the program. Without internet this must not block reading."""
    global _download
    if _download is not None:
        return
    log.info("Downloading sentence data...")
    _download = threading.Thread(target=_try_download, daemon=True)
    _download.start()
    _download.join(DOWNLOAD_WAIT)


def _try_download() -> None:
    """Download to a temporary folder first, so that a download that is cut off leaves no broken file behind."""
    done = False
    try:
        target = _data_folder() / "tokenizers" / "punkt_tab"
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
            fetched = Path(temporary) / "tokenizers" / "punkt_tab"
            if nltk.download("punkt_tab", download_dir=temporary, quiet=True) and fetched.is_dir():
                shutil.rmtree(target, ignore_errors=True)
                fetched.rename(target)
                done = True
    except Exception as error:  # Whatever goes wrong here, reading goes on
        log.debug(f"Download failed: {error}")
    if not done:
        log.warning("Could not download the sentence data. Is there internet?")


def _split_simply(text: str) -> List[str]:
    """Split after . ! or ?, with an optional quote mark, when a capital letter, digit or quote mark follows."""
    end = r"(?:(?<=[.!?])|(?<=[.!?]['\"\u2019\u201d]))"
    return [part for part in re.split(end + r"\s+(?=['\"\u2018\u201c]?[^\W_a-z])", text.strip()) if part]
