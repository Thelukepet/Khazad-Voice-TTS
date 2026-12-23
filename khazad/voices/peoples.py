"""Which voice group fits which people. Both voice engines use this table.

The names come from the NPC database, which has many names for the same people and some spelling faults.
"""

from typing import Optional

# The peoples with voices, and the races that use them, in lowercase
_PEOPLES = {
    "man": (
        "man", "men", "human", "woman", "race of man", "race of men", "beorning", "drúedain", "easterling", "gauredain",
        "gondor", "gondorian", "haradrim", "lossoth", "northmen", "rohirrim", "trév gállorg", "variag",
        # Not human, but they speak like people and have no voices of their own
        "earth-kin", "ent", "giant-kind", "goblin", "half-orc", "maia", "orc", "orc-kind", "river-maid", "uruk",
        # Once human
        "nazgûl", "shade", "the dead", "wraith",
    ),
    "elf": ("elf", "elves", "high elf"),
    "dwarf": ("dwarf", "dwarves", "stout-axe", "zhélruka"),
    "hobbit": ("hobbit", "hobbits", "river hobbit", "stoor"),
}  # fmt: skip
_PEOPLE_OF = {race: people for people, races in _PEOPLES.items() for race in races}

# On purpose without voices: animals, monsters and things. The narrator reads for them, as for a race that is in neither
# list. A test compares both lists with the database
NARRATED = frozenset({
    "aurochs", "avanc", "bat", "beast", "bird", "bog-lurker", "cat", "cervidae", "chicken", "cow", "critters", "deer",
    "dog", "dragon", "elk", "frog", "goat", "goose", "great eagle", "horse", "hound", "illusion", "lynx", "mearas",
    "mearh", "morroval(?)", "nameless", "neekerbreeker", "object", "pig", "raven", "rogmul", "shrew", "siegecraft",
    "spider", "turtle", "unknown", "warg", "wolf",
})  # fmt: skip

_GENDERS = {
    "female": ("female", "feale", "woman", "mare"),
    # The database has "Dwarf" as the gender of 26 NPCs. Nearly all dwarves in it are male
    "male": ("male", "make", "maile", "man", "stallion", "dwarf"),
}
_GENDER_OF = {written: gender for gender, spellings in _GENDERS.items() for written in spellings}


def gender_of(written: str) -> Optional[str]:
    """``male`` or ``female``, also for the spelling faults in the database. None for anything else."""
    return _GENDER_OF.get(_clean(written))


def voice_group(gender: str, race: str) -> Optional[str]:
    """The voice group, such as ``dwarf_male``. None when the narrator voice should be used."""
    people, spoken_as = _PEOPLE_OF.get(_clean(race)), gender_of(gender)
    return f"{people}_{spoken_as}" if people and spoken_as else None


def _clean(text: str) -> str:
    return (text or "").strip().lower()
