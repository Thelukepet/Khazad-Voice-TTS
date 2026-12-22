"""The voice memory files: one per mode and engine, and the names older versions used."""

import json

import pytest

from khazad.voices.memory import get_memory_file_path, load_npc_memory, save_npc_memory

MEMORY = {
    "thranduil": {
        "name": "Thranduil",
        "race": "Elf",
        "gender": "Male",
        "voice_id": "elf_male|1",
        "category": "elf_male",
    }
}


def test_each_mode_and_engine_has_its_own_file(user_folder):
    assert get_memory_file_path("retail", "kokoro") == user_folder / "npc_memory_retail_kokoro.json"

    save_npc_memory(MEMORY, "retail", "kokoro")

    assert load_npc_memory("retail", "kokoro") == MEMORY
    assert load_npc_memory("retail", "omnivoice") == {}
    assert load_npc_memory("echoes", "kokoro") == {}


@pytest.mark.parametrize("old_name", ["npc_memory_retail_lux.json", "npc_memory_retail.json"])
def test_the_file_of_an_older_version_is_taken_over(user_folder, old_name):
    (user_folder / old_name).write_text(json.dumps(MEMORY))

    assert load_npc_memory("retail", "omnivoice") == MEMORY
    assert get_memory_file_path("retail", "omnivoice").exists()
