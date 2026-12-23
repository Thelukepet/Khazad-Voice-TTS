"""Splits text into sentences."""

import re
import threading
from typing import List

import nltk

from khazad.settings.logs import setup_logger

log = setup_logger("SENTENCES")

# How long the first reading waits for the download, in seconds
DOWNLOAD_WAIT = 10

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
    try:
        return nltk.sent_tokenize(text)
    except (LookupError, OSError, ValueError):  # Missing or damaged
        _fetch_sentence_data()
    try:
        return nltk.sent_tokenize(text)
    except (LookupError, OSError, ValueError):
        return _split_simply(text)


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
    try:
        done = nltk.download("punkt_tab", quiet=True)
    except Exception as error:  # Whatever goes wrong here, reading goes on
        log.debug(f"Download failed: {error}")
        done = False
    if not done:
        log.warning("No sentence data and no internet: sentences are split with a simple rule.")


def _split_simply(text: str) -> List[str]:
    """Split after . ! or ?, with an optional quote mark, when a capital letter, digit or quote mark follows."""
    end = r"(?:(?<=[.!?])|(?<=[.!?]['\"\u2019\u201d]))"
    return [part for part in re.split(end + r"\s+(?=['\"\u2018\u201c]?[^\W_a-z])", text.strip()) if part]
