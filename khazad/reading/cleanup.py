"""Cleans up the mistakes OCR makes in quest text."""

import re
from typing import List

# Words of one or two letters. Anything else that short in front of the text is a misread icon.
_SHORT_WORDS = set(
    "mr dr st im éa ai ar ba eh hm la lo mm o oi ow a i ah am an as at be by do go ha he hi ho if in is it me my no of oh on or ox so to up us we ye".split()
)

# After these words, or before those, a loose 1 is the word I. Else it is a number, as in "1 piece of ore".
_BEFORE_I = "am as can could did do may must shall should than was will would".split()
_AFTER_I = (
    "admit agree almost already also always am appreciate ask asked assure beg believe believed came can cannot "
    "care confess could couldn't deem did didn't do don't doubt expect expected fear feared feel felt find found gave "
    "give go got guess had hate have haven't hear heard help hold hope hoped imagine just knew know learned leave "
    "like look lost love made may mean met might miss must need never not offer only owe promise promised really "
    "remember require said saw say see seek seem sensed sent shall should simply speak spoke still suggest suppose "
    "suspect swear take tell thank think thought told took tried trust understand wager want wanted was welcome went "
    "were will wish wished won't wonder worry would wouldn't"
).split()

_BEFORE_PART = "as because before but how if since so that until what when where which while who why".split()
_COUNTED = "and before casks? day difficulty hour minute more of or other pieces? to".split()

# (pattern, replacement), in this order. The marks around a word stay, because a quote mark tells who speaks.
_WORD_FIXES = [
    (re.compile(pattern), new)
    for pattern, new in (
        (r"\|", "I"),
        (r"(?<!\S)\](?!\S)", "I"),
        # 'T for 'I, but only where that makes a word: 'T, 'Tt, 'Tve. Not in 'Tis or 'There
        (r"(?<!\w)'Tl?(?=\s|'(?:ve|ll|m|d)\b)", "'I"),
        (r"(?<!\w)'T(?=[tfn]\b|n(?:deed|to|stead)\b|sn't\b)", "'I"),
        (r"(?<!\w)'T(?=(?:ve|m|d)\b)", "'I'"),
        (r"(?<!\w)'l(?=\s|'(?:ve|ll|m|d)\b)", "'I"),
        (r"\b[Il]am\b", "I am"),
        (r"\bIh(?=(?:e|ere|en|em|ese|ey|is|at|ose|anks?)\b)", "Th"),
        (rf"\b({'|'.join(_BEFORE_I)}) 1(?![\w-]| (?:{'|'.join(_COUNTED)})\b)", r"\1 I"),
        # At the start of a sentence or part of one: "that 1 approve", but not "bring 1 boar"
        (rf"((?:^|[.!?,;:] |\b(?:{'|'.join(_BEFORE_PART)}) )['\"]?)1(?= (?!(?:{'|'.join(_COUNTED)})\b)[a-z])", r"\1I"),
        (rf"(?<![\w.,-])1(?='(?:ve|ll|m|d)\b|,? (?:{'|'.join(_AFTER_I)})\b)", "I"),
        # Someone can goad a troll. Before a noun, as in "goad work", it is a misread "good"
        (r"\bgoad\b(?! (?:an?|h[ei][rms]|it|them|the|th[eo]se|us|me|you|your|its|their|my|our|[A-Z]))", "good"),
        (r"\bGoad\b", "Good"),
        (r"\bOres\b", "Orcs"),
    )
]

# "Ore" is nearly always a misread "Orc", except in the company of mining words
_ORE_BEFORE = re.compile(r"\b(?:pieces?|lumps?|chunks?|loads?|carts?|veins?|deposits?) of (?:\w+ )?$|\b(?:iron|copper|tin|silver|gold|mithril) $", re.IGNORECASE)
_ORE_AFTER = re.compile(r"[- ](?:house|nodes?|deposits?|veins?|trader|alone)\b", re.IGNORECASE)


def _fix_ore(match: re.Match) -> str:
    before, after = match.string[: match.start()], match.string[match.end() :]
    if _ORE_BEFORE.search(before) or _ORE_AFTER.match(after):
        return "Ore"
    # "Ore can be found": a single orc is always "an Orc" or "the Orc"
    if re.search(r"(?:^|[.!?] )['\"]?$", before) and re.match(r" (?:is|has|can|may)\b", after):
        return "Ore"
    return "Orc"


def remove_leading_junk(text: str) -> str:
    """Remove what OCR makes of the leaf icon in front of the text, such as ``1h ia,`` or ``Le ae``.

    That is a run of pieces of at most two letters, before a quote mark or a capital letter. A run that
    could be the start of a sentence, such as ``It is``, stays.
    """
    pieces = list(re.finditer(r"\S+", text))
    junk = False
    for i, piece in enumerate(pieces):
        word = re.sub(r"[\W_]", "", piece.group())
        starts_text = re.match(r"['\"\u2018\u2019\u201c]?[A-Z]|['\"\u2018\u2019]", piece.group())
        if junk and starts_text and (len(word) > 2 or not piece.group()[0].isalpha() or word.lower() in _SHORT_WORDS):
            return text[piece.start() :]
        if len(word) > 2 or re.match(r"['\"\u2018\u2019].|\u201c\w", piece.group()):
            return text
        # A loose mark is junk only in front: "I - we - I can" is real
        real = (i > 0 and not word) or word.isdigit() or word.lower() in _SHORT_WORDS
        if not real or (i == 0 and word.islower()):
            junk = True
    return text


def remove_objective(text: str) -> str:
    """Remove the objective that Echoes shows below the quest text, such as ``Talk to Dori``.

    ``text`` still has its lines. The objective has no full stop, and comes after an empty line or a closing
    quote mark.
    """
    lines = text.rstrip().split("\n")
    ends = [i for i, line in enumerate(lines) if re.search(r"[.!?'\"\u2019\u201d]\s*$", line)]
    if not ends or ends[-1] == len(lines) - 1:
        return text
    last = ends[-1]
    below = "\n".join(lines[last + 1 :])
    after_quote = re.search(r"['\"\u2019\u201d]\s*$", lines[last])
    if (after_quote or below.startswith("\n")) and re.match(r"\s*[A-Z]", below):
        return "\n".join(lines[: last + 1])
    return text


def clean_ocr_errors(sentences: List[str]) -> List[str]:
    """Correct words that OCR often misreads in the font of the game, such as ``'lam`` for ``'I am``.

    A word is only changed where the result is a word and the original is unlikely, so ``'Tis``, ``1st`` and
    ``1 piece of Ore`` stay. Colour codes are removed.
    """
    cleaned = []
    for sentence in sentences:
        sentence = re.sub(r"</?rgb[^>]*>", "", sentence)
        sentence = sentence.replace("\u2018", "'").replace("\u2019", "'").strip()
        for pattern, new in _WORD_FIXES:
            sentence = pattern.sub(new, sentence)
        sentence = re.sub(r"\bOre\b", _fix_ore, sentence).strip()
        if sentence:
            cleaned.append(sentence)
    return cleaned
