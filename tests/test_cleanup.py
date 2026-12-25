"""The text without colour codes, OCR junk and wrong corrections."""

import re

import pytest

from khazad.reading.cleanup import clean_ocr_errors, remove_leading_junk, remove_objective


@pytest.mark.parametrize(
    "text",
    [
        "'Tis a fine day.",
        "'There you are! 'Take this.",
        "'let us go.'",
        "You'll see that he'll come.",
        "Bring me 1 piece of Ore.",
        "Ore can be found in the hills.",
        "The Ore-house is near.",
        "Collect iron ore from the mine.",
        "The 1st Age ended.",
        "Bring 1 boar to Chapter 1.",
        "We may goad them into lashing out.",
        "Press the 'T' key.",
        "There is 1 left.",
        "You have 1 more.",
        "Kill 1 orc and 1 warg.",
        "Bring iron Ore.",
        "Go and goad a troll.",
    ],
)
def test_good_text_stays(text):
    assert clean_ocr_errors([text]) == [text]


@pytest.mark.parametrize(
    "misread, right",
    [
        ("Slay the Ore", "Slay the Orc"),
        ("A band of Ores", "A band of Orcs"),
        ("1 am here", "I am here"),
        ("| am here", "I am here"),
        ("But if ] was pressed", "But if I was pressed"),
        ("What can 1 do?", "What can I do?"),
        ("'lam worried", "'I am worried"),
        ("'l will consider", "'I will consider"),
        ("'T've already sent my Gimli", "'I've already sent my Gimli"),
        ("'Tt is good", "'It is good"),
        ("'Ihe road", "'The road"),
        ("A goad day", "A good day"),
        ("\u2018Well met\u2019", "'Well met'"),
        ("<rgb=#FF0000>Danger</rgb>", "Danger"),
    ],
)
def test_misread_words_are_corrected(misread, right):
    assert clean_ocr_errors([misread]) == [right]


@pytest.mark.parametrize("junk", ["he ia, ", "1h ia, ", "\u201c ia, ", "ot ia, ", "Le ae ", "Le a ", "a ", "ae o a e f "])
@pytest.mark.parametrize("text", ["'Ah, you're here.", "\u2018Ah, you're here."])
def test_junk_of_the_leaf_icon_is_removed(junk, text):
    assert remove_leading_junk(junk + text) == text


@pytest.mark.parametrize(
    "text",
    [
        "It is 'late', they say.",
        "\u201cAh, me!\u201d",
        "'I do. We go.'",
        "10 Orcs remain.",
        "Mr. Frodo is here.",
        "I am Tindr.",
        "Ho la, Silent One! You saw.",
        "I - we - I can scarcely believe it.",
        "Eh? Who's there?",
        "Oh, 'tis late.",
        "you explain that a Rune-keeper may help.",
        "",
    ],
)
def test_a_real_start_stays(text):
    assert remove_leading_junk(text) == text


@pytest.mark.parametrize(
    "text, kept",
    [
        ("'Give him a hand.'\n\nTalk to Gimli\n", "'Give him a hand.'"),
        ("'Head east.'\nDefeat cave-claws (0/6)\n", "'Head east.'"),
        ("\u2018Follow mel!\n\nFollow Otur", "\u2018Follow mel!"),
        ("'Go.'\n\nSearch the rubble of the old\nhalls for scrolls", "'Go.'"),
    ],
)
def test_the_objective_is_removed(text, kept):
    assert remove_objective(text) == kept


@pytest.mark.parametrize(
    "text",
    [
        "'These halls.\n\n'You see.'",
        "'Go.'\n\nNerys lowers her voice.",
        "It is far.\nThen you go to the hall",  # The full stop was not read
        "'It is far.'\nand then home",
        "Talk to Gimli",
    ],
)
def test_text_without_an_objective_stays(text):
    assert remove_objective(text) == text


def test_the_database_has_no_codes_left(database):
    """All texts, in every version that a player can see."""
    from khazad.quests.player_names import replace_player_vars
    from khazad.quests.word_choices import all_versions

    count = database.conn.execute("SELECT COUNT(*) FROM quest_text").fetchone()[0]
    assert count == 106_011
    texts = {passage.text for passages in database._passages_by_title.values() for passage in passages}
    for text in texts:
        for version in all_versions(text):
            spoken = replace_player_vars(version, {})
            assert not re.search(r"rgb|[${}|\[\]\\]|</?[bu]>|<#", spoken), spoken
