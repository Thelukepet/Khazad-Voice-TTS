"""Settings survive a restart, and old settings files keep working."""

import configparser

import pytest

from khazad.lab import settings_page
from khazad.lab.settings_page import get_current_settings, save_changes, save_settings


def on_disk(user_folder):
    saved = configparser.ConfigParser()
    saved.read(user_folder / "config.ini")
    return saved


def test_the_first_start_writes_the_defaults(user_folder):
    saved = on_disk(user_folder)
    assert saved["TTSSettings"]["default_volume"] == "0.4"
    assert saved["TTSSettings"]["omnivoice_volume"] == "0.5"
    assert saved["TTSSettings"]["tts_speed"] == "1.1"
    assert saved["Keys"]["echoes_read_key"] == "middle_mouse"
    assert saved["Keys"]["stop_key"] == "f12"
    assert saved["TTSSettings"]["npc_name_max_age"] == "60"
    assert saved["TTSSettings"]["narrator_voice_file"] == "narrator_1.flac"
    assert saved["Detection"]["template_threshold"] == "0.7"
    assert saved["OCRSettings"]["tesseract_cmd"] == "auto"


def test_an_older_file_keeps_its_values_and_gets_the_new_keys(user_folder, restart):
    (user_folder / "config.ini").write_text(
        "[TTSSettings]\ntts_speed = 0.9\n[Mine]\nnote = keep\n"
    )

    settings = restart()

    assert settings.get_float("TTSSettings", "tts_speed") == 0.9
    assert settings.get_float("TTSSettings", "default_volume") == 0.4
    assert on_disk(user_folder)["Mine"]["note"] == "keep"


UNUSED = {
    "Paths": ["data_dir", "user_data_dir", "screenshots_dir"],
    "Detection": ["static_template_threshold"],
    "TextBoxOffsets": ["corner_offset_x", "corner_offset_y", "padding_icon_y", "padding_intersect_x", "min_box_dim"],
    "TTSSettings": ["quest_trigger_mode", "quest_trigger_key", "quest_window_mode"],
}


def test_settings_that_nothing_reads_are_not_written(user_folder):
    saved = on_disk(user_folder)
    assert not saved.has_section("TextBoxOffsets")
    for section, keys in UNUSED.items():
        for key in keys:
            assert not saved.has_option(section, key)


def test_unused_settings_in_an_older_file_are_left_alone(user_folder, restart):
    old = configparser.ConfigParser()
    old.read_dict({section: {key: "7" for key in keys} for section, keys in UNUSED.items()})
    with open(user_folder / "config.ini", "w") as f:
        old.write(f)

    restart()

    saved = on_disk(user_folder)
    for section, keys in UNUSED.items():
        for key in keys:
            assert saved[section][key] == "7"


def test_voice_lab_settings_survive_a_restart(restart):
    chosen = {
        "volume": 0.3,
        "omnivoice_volume": 0.6,
        "speed": 1.3,
        "steps": 24,
        "threshold": 0.8,
        "tesseract": "/opt/tesseract",
        "chunk_size": 1,
        "narrator_voice_file": "narrator_2.flac",
        "gender": "Female",
        "automatic_reading": False,
        "retail_read_key": "f7",
        "echoes_read_key": "mouse4",
        "static_read_key": "t",
        "stop_key": "f8",
    }
    save_settings(chosen)
    restart()
    assert get_current_settings() == chosen


def test_saving_without_a_narrator_keeps_the_narrator(restart):
    save_settings({"narrator_voice_file": "narrator_2.flac"})
    save_changes({"narrator_voice_file": "", "volume": 0.3}, get_current_settings())
    restart()
    assert get_current_settings()["narrator_voice_file"] == "narrator_2.flac"


def test_the_chosen_device_survives_a_restart(restart):
    restart().device = "cpu"
    assert restart().device == "cpu"


def test_an_unknown_device_is_refused(restart):
    with pytest.raises(ValueError):
        restart().device = "toaster"


# Automatic reading, the read key in retail, Echoes and static, and the stop key
KEYS = [True, "", "middle_mouse", "middle_mouse", "f12"]


@pytest.fixture
def voice_lab():
    """What the save buttons of Voice Lab do, and what a freshly opened window shows."""
    from khazad.lab.ui import create_ui

    handlers = {f.fn.__name__: f.fn for f in create_ui().fns.values() if f.fn}
    defaults = get_current_settings()
    return handlers["gs_save"], handlers["save_wrapper"], {"guided": defaults, "configuration": defaults}


def test_saving_one_page_keeps_what_the_other_page_saved(voice_lab, restart):
    guided, configuration, shown = voice_lab
    page = [0.4, 0.9, 1.4, 12, "tesseract", 0, 0.7, "narrator_1.flac", ""]

    *_, shown = configuration(*page, shown, *KEYS)  # OmniVoice volume, speed and steps
    _, shown = guided(0.3, 1.1, shown)  # Volume. Still shows the old speed
    page[3] = 10
    *_, shown = configuration(*page, shown, *KEYS)  # Steps. Still shows the old volume

    restart()
    settings = get_current_settings()
    assert (settings["volume"], settings["omnivoice_volume"]) == (0.3, 0.9)
    assert (settings["speed"], settings["steps"]) == (1.4, 10)


def test_a_value_can_be_changed_back(voice_lab):
    guided, _, shown = voice_lab
    _, shown = guided(0.3, 1.1, shown)
    _, shown = guided(0.4, 1.1, shown)
    assert get_current_settings()["volume"] == 0.4
    assert "nothing was saved" in guided(0.4, 1.1, shown)[0]


def test_an_outdated_page_says_so_and_can_still_be_saved(voice_lab):
    guided, _, shown = voice_lab
    save_settings({"volume": 0.8})  # On another page, or before this page was reloaded

    message, shown = guided(0.4, 1.1, shown)
    assert "volume 0.8" in message
    assert get_current_settings()["volume"] == 0.8

    guided(0.4, 1.1, shown)
    assert get_current_settings()["volume"] == 0.4


def test_saving_does_not_pin_the_tesseract_that_was_found(voice_lab, user_folder):
    _, configuration, shown = voice_lab
    found = shown["configuration"]["tesseract"]
    configuration(0.5, 0.5, 1.1, 16, found, 0, 0.7, "narrator_1.flac", "", shown, *KEYS)
    assert on_disk(user_folder)["OCRSettings"]["tesseract_cmd"] == "auto"


def test_saving_keeps_what_another_window_saved(user_folder, restart):
    settings = restart()
    other = on_disk(user_folder)
    other["PlayerIdentity"]["character_name"] = "Luthred"
    with open(user_folder / "config.ini", "w") as f:
        other.write(f)

    settings.change("TTSSettings", {"tts_speed": 0.9})

    assert on_disk(user_folder)["PlayerIdentity"]["character_name"] == "Luthred"
    assert on_disk(user_folder)["TTSSettings"]["tts_speed"] == "0.9"


def test_voice_lab_saves_the_gender(voice_lab, restart):
    _, configuration, shown = voice_lab
    page = [0.4, 0.5, 1.1, 16, shown["configuration"]["tesseract"], 0, 0.7, "narrator_1.flac"]
    *_, shown = configuration(*page, "Female", shown, *KEYS)
    assert restart().get_str("PlayerIdentity", "character_gender") == "Female"
    configuration(*page, "", shown, *KEYS)
    assert restart().get_str("PlayerIdentity", "character_gender") == ""


@pytest.fixture
def save_keys(voice_lab):
    """Save the page Configuration with these keys. Returns the message."""
    _, configuration, shown = voice_lab

    def save(*keys):
        page = [0.4, 0.5, 1.1, 16, shown["configuration"]["tesseract"], 0, 0.7, "narrator_1.flac", ""]
        return configuration(*page, shown, *keys)[0]

    return save


def key_settings():
    settings = get_current_settings()
    return [settings[name] for name in ("automatic_reading", *settings_page._KEYS)]


def test_voice_lab_saves_the_keys(save_keys, restart):
    message = save_keys(False, "F7", "mouse4", "t", "f8")
    assert "automatic reading off" in message and "retail read key f7" in message
    restart()
    assert key_settings() == [False, "f7", "mouse4", "t", "f8"]
    save_keys(True, "", "", "", "")
    restart()
    assert key_settings() == KEYS


def test_an_unknown_key_is_not_saved(save_keys):
    message = save_keys(True, "", "banana", "f6", "f12")
    assert "no key 'banana'" in message
    assert key_settings() == [True, "", "middle_mouse", "f6", "f12"]


@pytest.mark.parametrize("read, stop", [("f12", "f12"), ("f7", "middle_mouse"), ("f7", "f7")])
def test_a_key_that_must_do_both_is_not_saved(save_keys, read, stop):
    assert "cannot both read and stop" in save_keys(True, read, "middle_mouse", "middle_mouse", stop)
    assert key_settings() == KEYS


def test_voice_lab_tells_which_key_reads_without_automatic_reading(save_keys):
    assert "MIDDLE MOUSE reads in retail" in save_keys(False, *KEYS[1:])
    assert "nothing was saved" in save_keys(False, *KEYS[1:])


def test_a_wrong_key_in_the_file_is_shown(restart):
    restart().change("Keys", {"stop_key": "f99"})
    assert get_current_settings()["stop_key"] == "f99"


def test_the_standard_key_of_retail_cannot_be_the_stop_key(save_keys):
    """Without automatic reading an empty field means the middle mouse button."""
    assert "cannot both read and stop" in save_keys(False, "", "mouse4", "mouse4", "middle_mouse")
    assert key_settings() == [False, *KEYS[1:]]
    assert "cannot both" not in save_keys(True, "", "mouse4", "mouse4", "middle_mouse")


def test_tesseract_on_the_path_is_found_on_windows(monkeypatch, restart):
    settings = restart()
    monkeypatch.setattr("khazad.settings.config.sys.platform", "win32")
    monkeypatch.setattr("khazad.settings.config.os.path.exists", lambda path: False)
    monkeypatch.setattr("khazad.settings.config.shutil.which", lambda name: r"D:\Tools\tesseract.exe")
    assert settings.tesseract_cmd == r"D:\Tools\tesseract.exe"
