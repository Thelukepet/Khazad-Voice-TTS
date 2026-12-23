"""Fills in the choices in quest text that depend on the player, such as ``${PLAYER:sister[f]|brother}``."""

import re
from itertools import product
from typing import List, NamedTuple

from rapidfuzz import fuzz

_CHOICE = re.compile(r"\$\{\w+:([^{}]*)\}")

# The marks in the game text. The first of each is used when nothing is known.
GENDERS = {"Male": "m", "Female": "f"}
_RACES = {"Man": "U", "Elf": "L", "Dwarf": "D", "Hobbit": "O", "Beorning": "B"}

# Longer pieces of text often have an OCR mistake, so from this many letters a fit of 85% is enough
_LONG_LENGTH, _LONG_FIT = 30, 85.0


class Player(NamedTuple):
    """The marks that are true for a player."""

    gender: str = "m"
    race: str = "U"

    @classmethod
    def from_settings(cls, gender: str, race: str, character_class: str) -> "Player":
        """Empty or unknown values give the form that the game uses for most players."""
        # The wizard has Beorning in the list of classes
        race = "Beorning" if character_class == "Beorning" else race
        return cls(GENDERS.get(gender, "m"), _RACES.get(race, "U"))


def fill_choices(text: str, player: Player) -> str:
    """The text as this player sees it."""
    return _CHOICE.sub(lambda match: _form(match[1], player), text)


def all_versions(text: str) -> List[str]:
    """Every version of the text that some player can see. Only the text itself when it has no choices."""
    if not _CHOICE.search(text):
        return [text]
    return list(dict.fromkeys(fill_choices(text, player) for player in _players()))


def fill_choices_from_screen(text: str, ocr_text: str, player: Player) -> str:
    """Fill in the forms that OCR saw. Where OCR did not see any of them, use the forms for ``player``."""
    if not _CHOICE.search(text):
        return text
    screen = _plain(ocr_text)

    def seen(candidate: Player) -> int:
        """How many of the forms for this player are on the screen, with the words next to them."""
        count = 0
        for match in _CHOICE.finditer(text):
            before = text[: match.start()].split(" ")[-2:]
            after = text[match.end() :].split(" ")[:2]
            words = " ".join([*before[:-1], before[-1] + _form(match[1], candidate) + after[0], *after[1:]])
            piece = _plain(re.sub(r"\$\{[^}]*\}?", "", words))
            count += fuzz.partial_ratio(piece, screen) >= (100.0 if len(piece) < _LONG_LENGTH else _LONG_FIT)
        return count

    # The first one wins when several are equal
    return fill_choices(text, max([player, *_players()], key=seen))


def _players() -> List[Player]:
    return [Player(gender, race) for gender, race in product(GENDERS.values(), _RACES.values())]


def _form(choice: str, player: Player) -> str:
    """The form with a mark that is true for the player, else the one without a mark."""
    unmarked = None
    forms = []
    for part in choice.split("|"):
        form, marks = re.fullmatch(r"(.*?)(?:\[([^\]]*)\])?", part, re.DOTALL).groups()
        forms.append(form)
        if marks is None:
            unmarked = form if unmarked is None else unmarked
        elif set(marks.replace(" ", "").split(",")) & set(player):
            return form
    return forms[0] if unmarked is None else unmarked


def _plain(text: str) -> str:
    """Only lowercase words, with a space around each, so that a part of a word does not count."""
    words = re.sub(r"[^\w\s]", "", text.lower()).split()
    return f" {' '.join(words)} "
