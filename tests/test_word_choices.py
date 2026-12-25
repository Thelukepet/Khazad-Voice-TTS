"""Words in quest text that depend on the gender or race of the player."""

import pytest

from khazad.quests.word_choices import Player, all_versions, fill_choices, fill_choices_from_screen
from khazad.settings.config import ConfigManager

BROTHER = "Go with caution, my ${PLAYER:sister[f]|brother}. The road is long."
TEACHER = "${RACE:Jill is a teacher|Blossom is a teacher[O]|Loftur is a teacher[D]}. Go there."


@pytest.mark.parametrize(
    "player, sister, teacher",
    [
        (Player(), "brother", "Jill"),
        (Player("f", "D"), "sister", "Loftur"),
        (Player("m", "L"), "brother", "Jill"),
    ],
)
def test_the_form_follows_the_player(player, sister, teacher):
    assert fill_choices(BROTHER, player) == f"Go with caution, my {sister}. The road is long."
    assert fill_choices(TEACHER, player) == f"{teacher} is a teacher. Go there."


def test_forms_can_have_several_marks_or_all_have_one():
    assert fill_choices("${RACE:Jon[U,D,L]|Mundo[O]}", Player("m", "D")) == "Jon"
    assert fill_choices("${PLAYER:she[f]|he[m]}", Player()) == "he"


def test_every_version_is_known():
    assert set(all_versions(BROTHER)) == {fill_choices(BROTHER, Player(g)) for g in "mf"}
    assert all_versions("No choice.") == ["No choice."]


@pytest.mark.parametrize("own", [Player("m"), Player("f")])
@pytest.mark.parametrize("form", ["sister", "brother"])
def test_the_screen_decides(own, form):
    screen = f"Go with caution, my {form}. The road is long."
    assert fill_choices_from_screen(BROTHER, screen, own) == screen


def test_the_player_decides_when_the_word_cannot_be_read():
    for own, form in ((Player("m"), "brother"), (Player("f"), "sister")):
        spoken = fill_choices_from_screen(BROTHER, "Go with caution, my #i%r. The road is long.", own)
        assert spoken == f"Go with caution, my {form}. The road is long."


def test_settings_of_the_player():
    assert Player.from_settings("", "", "") == Player("m", "U")
    assert Player.from_settings("Female", "Elf", "Hunter") == Player("f", "L")
    assert Player.from_settings("Male", "Man", "Beorning") == Player("m", "B")


@pytest.mark.parametrize("gender, form", [("", "brother"), ("Male", "brother"), ("Female", "sister")])
def test_a_quest_uses_the_gender_in_the_settings(database, gender, form):
    ConfigManager().config.set("PlayerIdentity", "character_gender", gender)
    seen = "'Ofolmóth was last seen among the ruins just ahead. Let us go forward with caution, my"
    match = database.match_quest_text("Instance: Hatred of Bear and Man", seen)
    assert match["text"].endswith(f"with caution, my {form}.'")
