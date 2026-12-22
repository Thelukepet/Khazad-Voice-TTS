"""Settings survive a restart, and old settings files keep working."""

import configparser

import pytest

from khazad.lab.settings_page import get_current_settings, save_settings


def on_disk(user_folder):
    saved = configparser.ConfigParser()
    saved.read(user_folder / "config.ini")
    return saved


def test_the_first_start_writes_the_defaults(user_folder):
    saved = on_disk(user_folder)
    assert saved["TTSSettings"]["default_volume"] == "0.4"
    assert saved["TTSSettings"]["omnivoice_volume"] == "0.5"
    assert saved["TTSSettings"]["tts_speed"] == "1.1"
    assert saved["TTSSettings"]["quest_window_mode"] == "auto"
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
    "TTSSettings": ["quest_trigger_mode", "quest_trigger_key"],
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
    save_settings(0.3, 0.6, 1.3, 24, 0.8, "/opt/tesseract", 1, "narrator_2.flac")

    restart()

    assert get_current_settings() == {
        "volume": 0.3,
        "omnivoice_volume": 0.6,
        "speed": 1.3,
        "steps": 24,
        "threshold": 0.8,
        "tesseract": "/opt/tesseract",
        "chunk_size": 1,
        "narrator_voice_file": "narrator_2.flac",
    }


def test_saving_without_a_narrator_keeps_the_narrator(restart):
    save_settings(0.3, 0.6, 1.3, 24, 0.8, "auto", 1, "narrator_2.flac")
    save_settings(0.4, 0.6, 1.3, 24, 0.8, "auto", 1)
    restart()
    assert get_current_settings()["narrator_voice_file"] == "narrator_2.flac"


def test_the_chosen_device_survives_a_restart(restart):
    restart().device = "cpu"
    assert restart().device == "cpu"


def test_an_unknown_device_is_refused(restart):
    with pytest.raises(ValueError):
        restart().device = "toaster"
