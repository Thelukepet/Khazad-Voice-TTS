"""Finding the database text of a quest from its title and the text on the screen."""

import sqlite3
from collections import defaultdict

import pytest

from khazad.quests.building import remove_markup
from khazad.quests.word_choices import Player, fill_choices
from khazad.settings.folders import SHIPPED

DATABASE = SHIPPED["npc_data_path"].with_suffix(".db")
SEPARATE_WAYS = "Book 5, Chapter 1: Separate Ways"
HALBARAD = (
    "Halbarad is at the camp in the Gravenwood, trying to decide how to safely proceed with "
    "the Grey Company's mission and how to help Théodred at the same time."
)
ON_SCREEN = {"${PLAYER}": "Luthred", "${PLAYER_NAME}": "Luthred", "${RACE}": "Dwarf", "${CLASS}": "Hunter"}


def query(sql: str, *values) -> list:
    conn = sqlite3.connect(DATABASE)
    try:
        return conn.execute(sql, values).fetchall()
    finally:
        conn.close()


def on_screen(text: str) -> str:
    """The text as the game shows it to a man."""
    text = fill_choices(remove_markup(text), Player())
    for mark, value in ON_SCREEN.items():
        text = text.replace(mark, value)
    return text


@pytest.fixture(scope="module")
def shared_titles():
    """Title -> {quest id: texts}, for the titles that more than one quest has."""
    rows = query(
        "SELECT q.title, q.quest_id, t.text_content FROM quests q JOIN quest_text t USING (quest_id) "
        "WHERE q.title_lower IN (SELECT title_lower FROM quests GROUP BY title_lower HAVING COUNT(*) > 1)"
    )
    titles = defaultdict(lambda: defaultdict(list))
    for title, quest_id, text in rows:
        titles[title.lower()][quest_id].append(text)
    return titles


def test_finds_the_right_quest_among_equal_titles(database):
    assert database.match_quest_text(SEPARATE_WAYS, HALBARAD)["text"] == HALBARAD


def test_every_quest_with_a_shared_title_is_found_by_each_of_its_texts(database, shared_titles):
    assert sum(map(len, shared_titles.values())) == 1307
    wrong = []
    for title, quests in shared_titles.items():
        for text in {text for texts in quests.values() for text in texts}:
            match = database.match_quest_text(title, on_screen(text))
            # Another quest is fine when it shows the same text
            if not match or on_screen(text).lower() not in [on_screen(t).lower() for t in quests[match["quest_id"]]]:
                wrong.append((title, text[:60]))
    assert wrong == []


@pytest.mark.parametrize("clicked", ["Santtu", "Valtteri", "Eija"])
@pytest.mark.parametrize("misread", [False, True])
def test_the_clicked_npc_decides_between_equal_texts(database, shared_titles, clicked, misread):
    text = equal_text(shared_titles, "venturing forth", "'Incredible. The northern road")
    name = clicked[:-1] if misread else clicked
    assert database.match_quest_text("Venturing Forth", text, npc_name=name)["npc_name"] == clicked


def test_equal_texts_of_several_npcs_do_not_name_a_wrong_speaker(database, shared_titles):
    text = equal_text(shared_titles, "venturing forth", "'Incredible. The northern road")
    # The player clicked somebody else: the database cannot know who speaks
    assert database.match_quest_text("Venturing Forth", text, npc_name="Gimli")["npc_name"] is None
    # Nobody is known: one of them is better than nobody
    assert database.match_quest_text("Venturing Forth", text)["npc_name"] in ("Santtu", "Valtteri", "Eija")


def test_the_clicked_npc_does_not_win_from_a_better_text(database):
    others = [
        npc
        for (npc,) in query(
            "SELECT DISTINCT t.npc_name FROM quests q JOIN quest_text t USING (quest_id) "
            "WHERE q.title = ? AND t.npc_name <> ''",
            SEPARATE_WAYS,
        )
    ]
    assert others
    for npc in others:
        assert database.match_quest_text(SEPARATE_WAYS, HALBARAD, npc_name=npc)["text"] == HALBARAD


def test_titles_that_differ_in_punctuation_are_compared_too(database):
    rows = query(
        "SELECT q.title, t.text_content FROM quests q JOIN quest_text t USING (quest_id) "
        "WHERE q.title_lower IN ('drive them out', 'drive them out!') AND t.text_type = 'bestower'"
    )
    assert len({title for title, _ in rows}) == 2
    for title, text in rows:
        match = database.match_quest_text("DRIVE THEM OUT", on_screen(text))
        assert match["title"] == title


def test_the_name_of_the_player_does_not_lower_the_score(database):
    title, text = query(
        "SELECT q.title, t.text_content FROM quests q JOIN quest_text t USING (quest_id) "
        "WHERE t.text_content LIKE '%${PLAYER}%' AND length(t.text_content) < 60 LIMIT 1"
    )[0]
    # "Bo" is on the screen, the database has a mark of nine characters there
    match = database.match_quest_text(title, text.replace("${PLAYER}", "Bo"))
    assert match["score"] > 0.95


@pytest.mark.parametrize("keep, found", [(2, True), (3, False)], ids=["half of the words", "a third"])
def test_text_that_does_not_fit_is_not_used(database, keep, found):
    words = " ".join(word for i, word in enumerate(HALBARAD.split()) if i % keep == 1)
    assert bool(database.match_quest_text(SEPARATE_WAYS, words)) is found


def equal_text(shared_titles, title, start):
    return next(on_screen(t) for texts in shared_titles[title].values() for t in texts if t.startswith(start))
