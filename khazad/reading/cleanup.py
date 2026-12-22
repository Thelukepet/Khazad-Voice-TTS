"""Cleans up the mistakes OCR makes in quest text."""

import re
from typing import List


def remove_leading_artifacts(text: str) -> str:
    """
    Removes OCR artifacts caused by icons (like the left leaf) bleeding into the text box.

    Logic:
    If the text starts with a sequence of lowercase letters, spaces, or weird symbols
    (like '|', 'a', 'ae'), followed immediately by a Capital Letter or Quote,
    we strip the prefix.

    Example:
    "ae o a e f "Greetings" -> "Greetings"
    "a 'I need" -> "'I need"
    """
    # Regex Explanation:
    # ^                 : Start of string
    # [a-z\s|/\\.,;:\-]+: Match 1+ lowercase chars, spaces, or noise symbols
    # (?=['"A-Z])       : Positive Lookahead - ensure it is followed by a Quote or Capital
    cleaned = re.sub(r"^[a-z\s|/\\.,;:\-]+(?=['\"A-Z])", "", text).strip()
    return cleaned


def clean_ocr_errors(sentences: List[str]) -> List[str]:
    """
    Fixes common OCR misinterpretations specific to the LOTRO font.
    e.g., '|' -> 'I', 'Iam' -> 'I am'.

    Also strips RGB markup tags from the game client (e.g.
    ``<rgb=#FF00FF00>...</rgb>``) so they aren't read aloud.

    Word-ambiguous fixes (``1`` → ``I``, ``Ore`` → ``Orc``) are only
    applied to whole words so real words like ``1st`` or the ore of a
    mountain are preserved.
    """
    replacements = {
        "|": "I",
        "\u2018": "'",
        "\u2019": "'",
        "'T": "'I",
        "'Ihe": "The",
        "'l": "I",
        "Iam": "I am",
        "Ihank": "Thank",
    }
    word_replacements = {
        "1": "I",
        "Ore": "Orc",
    }
    cleaned = []
    for s in sentences:
        # Strip RGB markup tags from the game client
        s = re.sub(r"<rgb=[^>]*>", "", s)
        s = re.sub(r"</rgb>", "", s)
        for old, new in replacements.items():
            s = s.replace(old, new)
        # Whole-word replacements only (preserve "1st", "Ore" the material)
        for old, new in word_replacements.items():
            s = re.sub(
                rf"(?<![A-Za-z0-9]){re.escape(old)}(?![A-Za-z0-9])",
                new,
                s,
            )
        s = re.sub(r"'lam\b", "I am", s, flags=re.IGNORECASE)
        s = re.sub(r"\bgoad\b", "good", s, flags=re.IGNORECASE)
        s = s.strip()
        if s:
            cleaned.append(s)
    return cleaned
