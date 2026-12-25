"""The first start of 2.0 on top of a 3.x install."""

import configparser
import json
import shutil
from pathlib import Path

import pytest

from khazad.quests.corrections import read_corrections
from khazad.quests.database import NPCDatabaseSQLite
from khazad.screen.templates import load_own_templates, user_template_files
from khazad.settings import migration
from khazad.settings.config import ConfigManager
from khazad.settings.folders import ASSETS
from khazad.settings.migration import take_over_files_of_version_3
from khazad.voices.choosing import VoiceChooser
from khazad.voices.cloned_voices import ClonedVoices
from khazad.voices.library import load_all_voices

A_SHIPPED_TEMPLATE = (ASSETS / "templates" / "start_leaf.png").read_bytes()
KEYS = {
    "data_dir": "data",
    "ref_audio_dir": "data/reference_audio",
    "templates_dir": "templates",
    "npc_data_path": "data/npc_data.csv",
    "quests_xml_path": "data/quests.xml",
    "quest_labels_xml_path": "data/quest_dialogue.xml",
}


class Install:
    """A 3.x install folder, with the files that 3.x shipped and some of the user's own."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.add("main.py", "3.x")
        self.add("templates/start_leaf.png", A_SHIPPED_TEMPLATE)
        self.add("data/npc_manual.csv", "# Manual NPC corrections\nForeman Otur,Male,Dwarf\n")
        shutil.copytree(ASSETS / "voices" / "narrator", folder / "data" / "reference_audio" / "narrator")

    def add(self, name: str, content: str | bytes) -> Path:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode() if isinstance(content, str) else content)
        return path

    def add_voice(self, name: str, content: str = "sound", text: str | None = "Mine") -> None:
        audio = self.add(f"data/reference_audio/{name}", content)
        if text:
            audio.with_suffix(".txt").write_text(text)

    def calibrate(self, prefix: str = "user", mode: str = "retail") -> None:
        for path in user_template_files(mode).values():
            self.add(f"templates/{path.name}", A_SHIPPED_TEMPLATE + prefix.encode())

    def files(self) -> dict:
        return {path: path.read_bytes() for path in self.folder.rglob("*") if path.is_file()}


@pytest.fixture
def start(user_folder, restart, monkeypatch, tmp_path):
    """Start 2.0 in a folder. The settings are the ones 3.x wrote in ``paths_of``, with ``chosen`` paths instead."""

    def start(folder: Path, paths_of: Path | None = None, **chosen):
        if paths_of or chosen:
            settings = configparser.ConfigParser()
            settings["TTSSettings"] = {"tts_speed": "0.9"}
            settings["Paths"] = {key: str((paths_of or folder) / place) for key, place in KEYS.items()} | chosen
            with open(user_folder / "config.ini", "w") as f:
                settings.write(f)
        monkeypatch.setattr(ConfigManager, "_find_project_root", staticmethod(lambda: folder))
        restart()
        take_over_files_of_version_3()
        return restart()

    return start


@pytest.fixture
def install(tmp_path):
    return Install(tmp_path / "Khazad")


def user_files(folder):
    return {
        path.relative_to(folder).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns)
        for path in folder.rglob("*")
        if path.is_file()
    }


def names(folder):
    return {name for name in user_files(folder) if name != "config.ini"}


def test_a_new_user_starts_with_an_empty_folder(start, user_folder, tmp_path):
    start(tmp_path)
    assert names(user_folder) == set()


def test_everything_of_the_user_is_copied_and_nothing_is_deleted(start, install, user_folder):
    install.calibrate()
    install.calibrate(mode="echoes")
    install.add_voice("elf_male/my_elf.wav")
    install.add("data/npc_manual.csv", "# Mine\nForeman Otur,Male,Dwarf\nGolodir,male,man\n")
    before = install.files()

    settings = start(install.folder, paths_of=install.folder)

    assert names(user_folder) == {
        *(f"templates/user_{key}.png" for key in ("start", "end", "corner", "intersect", "icon")),
        *(f"templates/echoes_{key}.png" for key in ("left_plant", "right_plant", "tl_corner", "br_corner")),
        "voices/elf_male/my_elf.wav",
        "voices/elf_male/my_elf.txt",
        "npc_manual.csv",
    }
    assert install.files() == before
    assert settings.get_float("TTSSettings", "tts_speed") == 0.9
    assert load_all_voices()["elf_male"][-1]["text"] == "Mine"
    assert set(read_corrections(user_folder / "npc_manual.csv")) == {"golodir"}
    assert load_own_templates("retail").keys() == user_template_files("retail").keys()


def test_starting_again_changes_nothing(start, install, user_folder):
    install.calibrate()
    install.add_voice("elf_male/my_elf.wav")
    start(install.folder, paths_of=install.folder)
    (user_folder / "voices" / "elf_male" / "my_elf.wav").unlink()  # The user no longer wants it
    before = user_files(user_folder)

    take_over_files_of_version_3()

    assert {n: c for n, (c, _) in user_files(user_folder).items()} == {n: c for n, (c, _) in before.items()}


def test_files_already_in_the_user_folder_are_never_replaced(start, install, user_folder, caplog):
    install.calibrate("old")
    install.add_voice("elf_male/my_elf.wav", "old")
    install.add("data/npc_manual.csv", "Golodir,Male,Elf\nMincham,Male,Man\n")
    for path in user_template_files("retail").values():
        path.parent.mkdir(exist_ok=True)
        path.write_text("new")
    (user_folder / "voices" / "elf_male").mkdir(parents=True)
    (user_folder / "voices" / "elf_male" / "my_elf.wav").write_text("new")
    (user_folder / "npc_manual.csv").write_text("# Note\nGolodir,Male,Man")

    start(install.folder, paths_of=install.folder)

    assert all(path.read_text() == "new" for path in user_template_files("retail").values())
    assert (user_folder / "voices" / "elf_male" / "my_elf.wav").read_text() == "new"
    assert (user_folder / "npc_manual.csv").read_text() == "# Note\nGolodir,Male,Man\nMincham,Male,Man\n"
    assert "another voice with the same name" in caplog.text


class TestVoices:
    def test_shipped_voices_stay_behind(self, start, install, user_folder):
        text = install.folder / "data" / "reference_audio" / "narrator" / "narrator.txt"
        text.write_bytes(text.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))  # As Git does on Windows
        start(install.folder, paths_of=install.folder)
        assert names(user_folder) == set()

    def test_a_shipped_voice_that_was_recorded_again_is_the_users_own(self, start, install, user_folder):
        install.add_voice("narrator/narrator_1.flac")
        start(install.folder, paths_of=install.folder)
        assert names(user_folder) == {"voices/narrator/narrator_1.flac", "voices/narrator/narrator_1.txt"}

    def test_a_shipped_voice_in_another_group_is_the_users_own(self, start, install, user_folder):
        shipped = (ASSETS / "voices" / "narrator" / "narrator_1.flac").read_bytes()
        install.add("data/reference_audio/man_male/narrator_1.flac", shipped)
        start(install.folder, paths_of=install.folder)
        assert names(user_folder) == {"voices/man_male/narrator_1.flac"}

    def test_the_text_can_come_from_the_file_of_the_group(self, start, install, user_folder):
        install.add_voice("High_Elf_Male/one.flac", text=None)
        install.add_voice("High_Elf_Male/two.flac", text=None)
        install.add("data/reference_audio/High_Elf_Male/high_elf_male.txt", "First\nSecond\n")
        start(install.folder, paths_of=install.folder)
        assert [v["text"] for v in load_all_voices()["high_elf_male"]] == ["First", "Second"]


class TestRememberedVoices:
    OLD = "elf_male/elf_male_no_longer_shipped.wav"

    @pytest.fixture(autouse=True)
    def _an_old_shipped_voice(self, install, monkeypatch):
        """Stands for the 89 voices of 3.0 that are gone from 2.0."""
        install.add_voice(self.OLD, text=None)
        install.add_voice("elf_male/elf_male_also_gone.wav", text=None)
        install.add("data/reference_audio/elf_male/elf_male_wav.txt", "One\nTwo\n")
        was_shipped = migration._was_shipped
        monkeypatch.setattr(
            migration, "_was_shipped", lambda path: path.parent.name == "elf_male" or was_shipped(path)
        )

    def remember(self, user_folder, **entry):
        entry = {"name": "Elrond", "race": "Elf", "gender": "Male", "category": "elf_male", **entry}
        (user_folder / "npc_memory_retail_omnivoice.json").write_text(json.dumps({"elrond": entry}))

    def voice_of_elrond(self):
        voices = ClonedVoices()
        voices.voice_library = load_all_voices()
        chosen = VoiceChooser(None, voices, "retail").choose("Elrond").voice_id
        category, _, number = chosen.partition("|")
        return Path(voices.voice_library[category][int(number)]["audio"]).name

    @pytest.mark.parametrize("remembered", [{"voice_file": Path(OLD).name}, {}], ids=["by name", "by number"])
    def test_an_npc_keeps_a_voice_that_is_no_longer_shipped(self, start, install, user_folder, remembered):
        self.remember(user_folder, voice_id="elf_male|1", **remembered)

        start(install.folder, paths_of=install.folder)

        assert self.voice_of_elrond() == Path(self.OLD).name
        assert names(user_folder) >= {f"voices/{self.OLD}"}
        assert "voices/elf_male/elf_male_also_gone.wav" not in names(user_folder)

    def test_the_chosen_narrator_is_kept(self, start, install, user_folder):
        (user_folder / "config.ini").write_text(
            f"[TTSSettings]\nnarrator_voice_file = {Path(self.OLD).name}\n"
        )
        start(install.folder)
        assert names(user_folder) == {
            f"voices/{self.OLD}",
            f"voices/{Path(self.OLD).with_suffix('.txt').as_posix()}",
        }


class TestPaths:
    def test_paths_of_the_install_folder_go(self, start, install, tmp_path):
        """D3: they kept pointing at the old folder."""
        settings = start(tmp_path / "new", paths_of=install.folder)
        assert settings.get_path("templates_dir") == ASSETS / "templates"
        assert settings.config.options("Paths") == []

    def test_the_old_folder_is_searched_when_2_0_is_installed_elsewhere(self, start, install, tmp_path, user_folder):
        install.calibrate()
        start(tmp_path / "new", paths_of=install.folder)
        assert (user_folder / "templates" / "user_start.png").exists()

    def test_a_moved_install_folder_is_found(self, start, install, tmp_path, user_folder):
        install.calibrate()
        settings = start(install.folder, paths_of=tmp_path / "where it was")
        assert (user_folder / "templates" / "user_start.png").exists()
        assert settings.config.options("Paths") == []

    def test_a_chosen_path_is_kept(self, start, install, tmp_path, user_folder):
        chosen = tmp_path / "mine" / "templates"
        shutil.copytree(ASSETS / "templates", chosen)
        for path in user_template_files("retail").values():
            (chosen / path.name).write_bytes(A_SHIPPED_TEMPLATE)

        settings = start(install.folder, paths_of=install.folder, templates_dir=str(chosen))

        assert settings.get_path("templates_dir") == chosen
        assert settings.config.options("Paths") == ["templates_dir"]
        assert (user_folder / "templates" / "user_start.png").exists()

    def test_a_chosen_path_on_a_drive_that_is_not_connected_is_kept(self, start, install, tmp_path):
        away = tmp_path / "unplugged" / "templates"
        settings = start(install.folder, paths_of=install.folder, templates_dir=str(away))
        assert settings.get_path("templates_dir") == away

    def test_an_old_install_folder_without_the_program_is_not_a_choice(self, start, install, tmp_path):
        (install.folder / "main.py").unlink()
        settings = start(tmp_path / "new", paths_of=install.folder)
        assert settings.config.options("Paths") == []

    def test_chosen_voices_are_used_together_with_the_own_ones(self, start, install, tmp_path, user_folder):
        chosen = Install(tmp_path / "elsewhere")
        chosen.add_voice("elf_male/chosen.wav")
        voices = chosen.folder / "data" / "reference_audio"
        (chosen.folder / "main.py").unlink()  # Not an install folder
        install.add_voice("elf_male/mine.wav")

        start(install.folder, paths_of=install.folder, ref_audio_dir=str(voices))

        assert [Path(v["audio"]).name for v in load_all_voices()["elf_male"]] == ["chosen.wav", "mine.wav"]
        assert names(user_folder) == {"voices/elf_male/mine.wav", "voices/elf_male/mine.txt"}


def test_when_copying_fails_the_program_starts_and_tries_again(start, install, user_folder, monkeypatch, caplog):
    install.add_voice("elf_male/my_elf.wav")

    def disk_full(path, content):
        raise OSError("No space left on device")

    with monkeypatch.context() as patch:
        patch.setattr(migration, "save_file", disk_full)
        settings = start(install.folder, paths_of=install.folder)
    assert "No space left on device" in caplog.text
    assert settings.get_path("ref_audio_dir") == ASSETS / "voices"
    assert names(user_folder) == set()

    start(install.folder)
    assert "voices/elf_male/my_elf.wav" in names(user_folder)


def test_one_unreadable_file_costs_nothing_else(start, install, user_folder, monkeypatch):
    """Found in review: later voices stayed behind, and the NPCs that had them were forgotten."""
    install.add_voice("elf_male/a_locked.wav")
    install.add_voice("elf_male/b_mine.wav")
    entry = {"voice_id": "elf_male|0", "voice_file": "a_locked.wav", "race": "Elf", "gender": "Male"}
    memory = user_folder / "npc_memory_retail_omnivoice.json"
    memory.write_text(json.dumps({"elrond": entry}))
    read_bytes = Path.read_bytes

    def locked(path):
        if path.name == "a_locked.wav":
            raise PermissionError("in use by another program")
        return read_bytes(path)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_bytes", locked)
        start(install.folder, paths_of=install.folder)
    assert "voices/elf_male/b_mine.wav" in names(user_folder)

    voices = ClonedVoices()
    voices.voice_library = load_all_voices()
    VoiceChooser(None, voices, "retail")
    assert "elrond" in json.loads(memory.read_text())

    start(install.folder)
    assert "voices/elf_male/a_locked.wav" in names(user_folder)


def test_remembered_voices_survive_a_drive_that_is_not_connected(user_folder, tmp_path):
    ConfigManager().config.read_dict({"Paths": {"ref_audio_dir": str(tmp_path / "gone")}})
    memory = user_folder / "npc_memory_retail_omnivoice.json"
    memory.write_text(json.dumps({"elrond": {"voice_id": "elf_male|0", "voice_file": "far_away.wav"}}))
    voices = ClonedVoices()
    voices.voice_library = {"elf_male": [{"id": 0, "audio": "mine.wav", "text": "Mine"}]}
    VoiceChooser(None, voices, "retail")
    assert "elrond" in json.loads(memory.read_text())


def test_the_users_corrections_go_before_the_shipped_ones(user_folder):
    (user_folder / "npc_manual.csv").write_bytes("Foreman Otur,female,elf\nLúthien,Female,Elf\n".encode())
    database = NPCDatabaseSQLite()
    assert database.lookup("Foreman Otur")[:2] == ("Female", "Elf")
    assert database.lookup("Lúthien")[:2] == ("Female", "Elf")


def test_main_takes_the_files_over(app, install, monkeypatch, user_folder):
    install.calibrate()
    monkeypatch.setattr(ConfigManager(), "base_dir", install.folder)
    app.start("--mode", "retail")
    assert (user_folder / "templates" / "user_start.png").exists()
