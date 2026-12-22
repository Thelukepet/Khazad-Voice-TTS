"""The voice memory files: one per mode and engine, and what older versions left behind."""

import json

import pytest

from khazad.voices.memory import get_memory_file_path, load_npc_memory, save_npc_memory

ELF = {"name": "Thranduil", "race": "Elf", "gender": "Male", "voice_id": "elf_male|1", "category": "elf_male"}
DWARF = {"name": "Gimli", "race": "Dwarf", "gender": "Male", "voice_id": "am_santa", "category": "dwarf male"}
SILENT = {"name": "Dori", "race": "Dwarf", "gender": "Male", "voice_id": "default", "category": "fallback"}
UNKNOWN = {"name": "Narrator", "race": "Narrator", "gender": "Narrator", "voice_id": "am_echo", "category": "narrator"}
MEMORY = {"thranduil": ELF}


def on_disk(user_folder, engine, mode="retail"):
    return json.loads((user_folder / f"npc_memory_{mode}_{engine}.json").read_text())


def test_each_mode_and_engine_has_its_own_file(user_folder):
    assert get_memory_file_path("retail", "kokoro") == user_folder / "npc_memory_retail_kokoro.json"

    save_npc_memory({"gimli": DWARF}, "retail", "kokoro")

    assert load_npc_memory("retail", "kokoro") == {"gimli": DWARF}
    assert load_npc_memory("retail", "omnivoice") == {}
    assert load_npc_memory("echoes", "kokoro") == {}


@pytest.mark.parametrize("old_name", ["npc_memory_retail_lux.json", "npc_memory_retail.json"])
def test_the_file_of_an_older_version_is_taken_over(user_folder, old_name):
    (user_folder / old_name).write_text(json.dumps(MEMORY))

    assert load_npc_memory("retail", "omnivoice") == MEMORY
    assert get_memory_file_path("retail", "omnivoice").exists()


@pytest.mark.parametrize("mode", ["retail", "static", "echoes"])
@pytest.mark.parametrize("first_engine", ["kokoro", "omnivoice"])
def test_kokoro_voices_move_to_their_own_file_once(user_folder, mode, first_engine):
    mixed = {"thranduil": ELF, "gimli": DWARF, "dori": SILENT}
    (user_folder / f"npc_memory_{mode}_omnivoice.json").write_text(json.dumps(mixed))

    load_npc_memory(mode, first_engine)

    assert on_disk(user_folder, "omnivoice", mode) == {"thranduil": ELF, "dori": SILENT}
    assert on_disk(user_folder, "kokoro", mode) == {"gimli": DWARF}

    before = {path: path.stat().st_mtime_ns for path in user_folder.iterdir()}
    assert load_npc_memory(mode, "kokoro") == {"gimli": DWARF}
    assert load_npc_memory(mode, "omnivoice") == {"thranduil": ELF, "dori": SILENT}
    assert {path: path.stat().st_mtime_ns for path in user_folder.iterdir()} == before


def test_moving_keeps_the_voice_that_kokoro_already_had(user_folder):
    save_npc_memory({"gimli": DWARF}, "retail", "kokoro")
    save_npc_memory({"gimli": {**DWARF, "voice_id": "bm_daniel"}}, "retail", "omnivoice")
    assert load_npc_memory("retail", "kokoro") == {"gimli": DWARF}


def test_a_failed_move_loses_no_voices(user_folder, monkeypatch, caplog):
    save_npc_memory({"gimli": DWARF}, "retail", "omnivoice")
    with monkeypatch.context() as broken_disk:
        broken_disk.setattr("khazad.voices.memory.save_file", refuse)
        load_npc_memory("retail", "kokoro")
    assert "could not be moved" in caplog.text
    assert load_npc_memory("retail", "kokoro") == {"gimli": DWARF}


def refuse(*args):
    raise OSError("the disk is full")


def test_a_full_disk_does_not_stop_the_reading(monkeypatch, caplog):
    monkeypatch.setattr("khazad.voices.memory.save_file", refuse)
    save_npc_memory(MEMORY, "retail", "kokoro")
    assert "the disk is full" in caplog.text


def test_a_failure_while_saving_keeps_the_old_voices():
    save_npc_memory(MEMORY, "retail", "omnivoice")
    with pytest.raises(TypeError):
        save_npc_memory({"gimli": object()}, "retail", "omnivoice")
    assert load_npc_memory("retail", "omnivoice") == MEMORY


def test_a_broken_voice_memory_is_kept_as_a_copy(user_folder, caplog):
    broken = '{"gimli": {"voice_id": "dwarf_ma'
    (user_folder / "npc_memory_retail_omnivoice.json").write_text(broken)
    save_npc_memory({**load_npc_memory("retail", "omnivoice"), **MEMORY}, "retail", "omnivoice")
    assert broken in [path.read_text() for path in user_folder.iterdir()]
    assert "npc_memory_retail_omnivoice.json is broken" in caplog.text


# --- From a reading to the file ---


def test_kokoro_remembers_voices_after_a_restart(reader, user_folder):
    save_npc_memory(MEMORY, "retail", "omnivoice")
    picks = iter(["am_onyx", "am_puck"])
    reader.voice.pick_voice = lambda gender, race: (next(picks), "elf male")
    reader.read("One.")
    reader.engine = None
    reader.read("Two.")
    assert reader.speaker.voices == {"am_onyx"}
    assert on_disk(user_folder, "omnivoice") == MEMORY


def test_an_npc_that_becomes_known_gets_its_own_voice(reader):
    reader.read("One.", npc="Nobody")
    reader.npcs.lookup.side_effect = lambda name: ("Female", "Elf", name)
    reader.read("Two.", npc="Nobody")
    assert reader.speaker.heard == [("One.", "narrator"), ("Two.", "Female Elf")]


def test_an_npc_that_an_older_version_remembered_as_narrator_gets_its_own_voice(reader, user_folder):
    (user_folder / "npc_memory_retail_omnivoice.json").write_text(json.dumps({"gimli": UNKNOWN}))
    reader.read("One.", npc="Gimli")
    assert reader.speaker.voices == {"Male Dwarf"}
