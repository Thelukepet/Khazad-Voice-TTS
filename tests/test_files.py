"""The user's files survive a crash, and a broken file is kept."""

import os

import numpy as np
import pytest
import soundfile as sf

from khazad.screen.layout import load_user_config
from khazad.settings.config import ConfigManager
from khazad.settings.files import read_json, save_file


def names(folder):
    return sorted(path.name for path in folder.iterdir())


@pytest.fixture
def power_cut(monkeypatch):
    """The program stops after writing, before the new file takes the place of the old one."""

    def stop(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(os, "replace", stop)


def test_a_crash_while_saving_keeps_the_old_file(tmp_path, power_cut):
    (tmp_path / "a.json").write_text("old")
    with pytest.raises(KeyboardInterrupt):
        save_file(tmp_path / "a.json", "new")
    assert (tmp_path / "a.json").read_text() == "old"
    assert names(tmp_path) == ["a.json"]


def test_saving_waits_for_a_program_that_has_the_file_open(tmp_path, monkeypatch):
    real, refusals = os.replace, [PermissionError(), PermissionError()]

    def replace(*args):
        if refusals:
            raise refusals.pop()
        real(*args)

    monkeypatch.setattr(os, "replace", replace)
    save_file(tmp_path / "new" / "a.json", "text")
    assert (tmp_path / "new" / "a.json").read_text() == "text"


def test_every_broken_file_gets_its_own_copy(tmp_path):
    for text in ('{"one', "[]"):
        (tmp_path / "a.json").write_text(text)
        assert read_json(tmp_path / "a.json") is None
    assert (tmp_path / "a.json.broken-1").read_text() == '{"one'
    assert (tmp_path / "a.json.broken-2").read_text() == "[]"
    assert names(tmp_path) == ["a.json.broken-1", "a.json.broken-2"]


def test_a_broken_file_that_is_open_elsewhere_is_copied(tmp_path, monkeypatch):
    path, real = tmp_path / "a.json", os.replace

    def replace(source, target):
        if source == path:
            raise PermissionError
        real(source, target)

    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    path.write_text('{"one')
    assert read_json(path) is None
    assert (tmp_path / "a.json.broken-1").read_text() == '{"one'


@pytest.mark.parametrize("broken", ["tts_speed = 0.9\n", "[A]\nx = 1\nx = 2\n", "[A]\nno value\n"])
def test_broken_settings_are_kept_as_a_copy(user_folder, restart, caplog, broken):
    (user_folder / "config.ini").write_text(broken)

    settings = restart()

    assert settings.get_float("TTSSettings", "tts_speed") == 1.1
    assert (user_folder / "config.ini.broken-1").read_text() == broken
    assert "config.ini.broken-1" in caplog.text


def test_a_crash_while_saving_keeps_the_settings(user_folder, restart, power_cut):
    before = (user_folder / "config.ini").read_text()
    with pytest.raises(KeyboardInterrupt):
        ConfigManager().change("TTSSettings", {"tts_speed": 2.0})
    assert (user_folder / "config.ini").read_text() == before


def test_settings_with_accents_from_an_older_version_on_windows(user_folder, restart, monkeypatch):
    monkeypatch.setattr("locale.getpreferredencoding", lambda *args: "cp1252")
    text = "[PlayerIdentity]\ncharacter_name = Lúthien\n"
    (user_folder / "config.ini").write_bytes(text.encode("cp1252"))
    assert restart().get_str("PlayerIdentity", "character_name") == "Lúthien"
    assert restart().get_str("PlayerIdentity", "character_name") == "Lúthien"
    assert not (user_folder / "config.ini.broken-1").exists()


def test_a_broken_calibration_is_kept_and_the_default_is_used(user_folder, caplog):
    (user_folder / "layout_retail.json").write_text('{"offsets": {')
    assert load_user_config("retail")["offsets"]
    assert (user_folder / "layout_retail.json.broken-1").exists()
    assert "layout_retail.json.broken-1" in caplog.text


def test_an_own_voice_is_saved_with_its_transcript(tmp_path, monkeypatch):
    from khazad.lab import library

    monkeypatch.setattr(library, "AUDIO_DIR", tmp_path / "voices")
    sf.write(tmp_path / "mine.flac", np.zeros(22 * 8000), 8000)

    assert library.save_voice(str(tmp_path / "mine.flac"), "elf_male", "My Elf", "Mae govannen") == (
        "Saved to elf_male/my_elf"
    )

    assert sf.info(tmp_path / "voices" / "elf_male" / "my_elf.wav").duration == 20
    assert names(tmp_path / "voices" / "elf_male") == ["my_elf.txt", "my_elf.wav"]
    assert library.get_samples_for_category("elf_male") == ["my_elf.wav"]
