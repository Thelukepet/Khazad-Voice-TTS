"""The keys: which names are allowed, and what happens with a wrong one."""

import pytest

from khazad.triggers import keys
from tests.driver import Button, Key, KeyCode, click, press_key, release_input


@pytest.fixture(autouse=True)
def _input():
    yield
    release_input()


def pressed(name, action) -> int:
    count = []
    keys.listen([(name, lambda: count.append(1))])
    action()
    return len(count)


@pytest.mark.parametrize(
    "name, action",
    [
        ("f8", lambda: press_key(Key.f8)),
        ("page_up", lambda: press_key(Key.page_up)),
        ("t", lambda: press_key(KeyCode(char="t"))),
        ("t", lambda: press_key(KeyCode(char="T"))),
        ("middle_mouse", lambda: click(Button.middle)),
        ("right_mouse", lambda: click(Button.right)),
        ("mouse4", lambda: click(Button.x1)),
        ("mouse5", lambda: click(Button.x2)),
    ],
)
def test_a_press_counts_once(name, action):
    assert pressed(name, action) == 1


@pytest.mark.parametrize("name", ["f8", "t", "middle_mouse"])
def test_other_keys_do_nothing(name):
    def others():
        press_key(Key.f12)
        press_key(KeyCode(char="q"))
        press_key(KeyCode(char=None))
        click(Button.left)
        click(Button.right)

    assert pressed(name, others) == 0


@pytest.mark.parametrize(
    "typed, name",
    [
        ("F8", "f8"),
        (" t ", "t"),
        ("Page Up", "page_up"),
        ("page-up", "page_up"),
        ("middle", "middle_mouse"),
        ("Middle Mouse", "middle_mouse"),
        ("right", "right_mouse"),
        ("mouse4", "mouse4"),
        ("-", "-"),
    ],
)
def test_names_are_read_forgivingly(typed, name):
    assert keys.key_name(typed) == name


# The left button plays the game: every click would start a reading
@pytest.mark.parametrize("typed", ["", "f99", "banana", "left", "left_mouse", "mouse9"])
def test_unknown_names(typed):
    assert keys.key_name(typed) is None


def test_every_offered_name_is_allowed():
    assert [name for name in keys.OFFERED if keys.key_name(name) != name] == []


def test_defaults_are_as_before():
    assert keys.chosen_keys("retail") == keys.Keys(read="", stop="f12", automatic=True)
    assert keys.chosen_keys("echoes") == keys.Keys(read="middle_mouse", stop="f12", automatic=False)
    assert keys.chosen_keys("static") == keys.Keys(read="middle_mouse", stop="f12", automatic=False)


@pytest.fixture
def choose(restart):
    return lambda **values: restart().change("Keys", values)


def test_each_mode_has_its_own_read_key(choose):
    choose(retail_read_key="f7", echoes_read_key="F6", static_read_key="t", stop_key="mouse5")
    assert [keys.chosen_keys(mode).read for mode in ("retail", "echoes", "static")] == ["f7", "f6", "t"]
    assert keys.chosen_keys("retail").stop == "mouse5"


def test_an_unknown_key_gives_a_message_and_the_default(choose, caplog):
    choose(echoes_read_key="banana", stop_key="f99")
    assert keys.chosen_keys("echoes") == keys.Keys(read="middle_mouse", stop="f12", automatic=False)
    assert "banana" in caplog.text and "f99" in caplog.text


def test_an_empty_key_gives_the_default(choose, caplog):
    choose(echoes_read_key="", stop_key="")
    assert keys.chosen_keys("echoes") == keys.Keys(read="middle_mouse", stop="f12", automatic=False)
    assert caplog.text == ""


@pytest.mark.parametrize("key", ["f12", "middle_mouse", "f8"])
def test_one_key_cannot_do_both(choose, caplog, key):
    choose(echoes_read_key=key, stop_key=key)
    assert keys.chosen_keys("echoes") == keys.Keys(read="middle_mouse", stop="f12", automatic=False)
    assert "both" in caplog.text


def test_retail_without_automatic_reading_always_has_a_read_key(choose):
    choose(automatic_reading="False")
    assert keys.chosen_keys("retail") == keys.Keys(read="middle_mouse", stop="f12", automatic=False)
    choose(retail_read_key="f7")
    assert keys.chosen_keys("retail").read == "f7"


def test_a_wrong_value_for_automatic_reading_gives_a_message_and_the_default(choose, caplog):
    choose(automatic_reading="maybe")
    assert keys.chosen_keys("retail").automatic
    assert "maybe" in caplog.text


@pytest.mark.parametrize("saved, used", [("f8", "f8"), ("t", "t"), ("middle_mouse", "middle_mouse")])
def test_the_key_from_a_static_calibration_of_version_3_starts_working(user_folder, restart, saved, used):
    (user_folder / "config.ini").write_text(f"[TTSSettings]\nquest_trigger_key = {saved}\n")
    restart()
    assert keys.chosen_keys("static").read == used
    # Chosen for static mode, so the other modes stay as they were
    assert keys.chosen_keys("echoes").read == "middle_mouse"
    assert keys.chosen_keys("retail").read == ""


def test_a_later_choice_wins_from_the_key_of_version_3(user_folder, restart):
    (user_folder / "config.ini").write_text("[TTSSettings]\nquest_trigger_key = f8\n")
    restart().change("Keys", {"static_read_key": "f6"})
    restart()
    assert keys.chosen_keys("static").read == "f6"


def test_a_read_key_that_also_stops_does_not_add_the_middle_button_to_retail(choose):
    choose(retail_read_key="f12")
    assert keys.chosen_keys("retail") == keys.Keys(read="", stop="f12", automatic=True)
