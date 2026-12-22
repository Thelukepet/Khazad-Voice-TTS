"""Takes over the user's own files from version 3.x, which kept them between the shipped files in the install folder.

Everything is copied to the user folder and nothing is deleted. A file that is already there is never replaced.
"""

import hashlib
from functools import cache
from pathlib import Path

from khazad.quests.corrections import (
    add_user_corrections,
    read_corrections,
    user_corrections_file,
)
from khazad.screen.templates import user_template_files
from khazad.settings.config import ConfigManager
from khazad.settings.files import save_file
from khazad.settings.folders import PLACES_IN_3, install_folder_of
from khazad.settings.logs import setup_logger
from khazad.voices.library import load_all_voices, load_voice_library, user_voices_dir
from khazad.voices.memory import load_voice_memory, save_voice_memory

log = setup_logger("MIGRATION")

# In config.ini, so that it is done once. Otherwise a voice that the user deletes would come back
_DONE = ("Migration", "files_of_version_3")

_SHIPPED_CORRECTIONS = {("Foreman Otur", "Male", "Dwarf")}


def take_over_files_of_3() -> None:
    """Do this before anything else reads the user's files. It never stops the program from starting."""
    settings = ConfigManager()
    install_folders = _install_folders_in(settings)
    if settings.get_str(*_DONE) and not install_folders:
        return

    folders = list(dict.fromkeys([*install_folders.values(), settings.base_dir]))
    complete = True
    for step in (_copy_templates, _copy_corrections, _copy_voices):
        try:
            step(settings, folders)
        except Exception as error:
            complete = False
            log.warning(f"Not all files of version 3 could be copied. The next start tries again. Reason: {error}")
    if complete:
        # The paths go last. They are needed to find the files when this has to be done again
        settings.change(_DONE[0], {_DONE[1]: "copied"})
        settings.remove("Paths", list(install_folders))


def _install_folders_in(settings: ConfigManager) -> dict[str, Path]:
    """The install folder per path that 3.x wrote in config.ini. This can be another folder than the current one."""
    found = {}
    for key in PLACES_IN_3:
        value = settings.get_str("Paths", key)
        if value and (folder := install_folder_of(key, value)):
            found[key] = folder
    return found


def _places(settings: ConfigManager, key: str, folders: list[Path]) -> list[Path]:
    """Where 3.x may have kept this. The place in config.ini goes first, because 3.x used that one."""
    in_config = settings.get_str("Paths", key)
    places = [Path(in_config)] if in_config else []
    return list(dict.fromkeys([*places, *(folder / PLACES_IN_3[key] for folder in folders)]))


def _copy_templates(settings: ConfigManager, folders: list[Path]) -> None:
    for mode in ("retail", "echoes"):
        own = user_template_files(mode)
        if all(path.exists() for path in own.values()):
            continue
        for place in _places(settings, "templates_dir", folders):
            # An incomplete set was never used, and parts of two sets do not fit together
            if all((place / path.name).exists() for path in own.values()):
                for path in own.values():
                    save_file(path, (place / path.name).read_bytes())
                log.info(f"Copied your {mode} calibration from {place}")
                break


def _copy_corrections(settings: ConfigManager, folders: list[Path]) -> None:
    known = set(read_corrections(user_corrections_file()))
    for place in _places(settings, "npc_data_path", folders):
        old = read_corrections(place.with_name("npc_manual.csv"))
        new = [row for key, row in old.items() if key not in known and row not in _SHIPPED_CORRECTIONS]
        if new:
            add_user_corrections(new)
            known.update(row[0].lower() for row in new)
            log.info(f"Copied {len(new)} NPC corrections from {place.parent}")


def _copy_voices(settings: ConfigManager, folders: list[Path]) -> None:
    places = [place for place in _places(settings, "ref_audio_dir", folders) if place.is_dir()]
    if not places:
        return
    memories = _name_remembered_voices(load_voice_library(places[0]))
    # Many voices of 3.0 are no longer shipped. The ones that an NPC speaks with are copied, so the NPC keeps its voice
    in_use = {settings.get_str("TTSSettings", "narrator_voice_file")}
    in_use.update(entry.get("voice_file") for memory in memories for entry in memory.values())
    in_use -= {Path(voice["audio"]).name for voices in load_all_voices().values() for voice in voices}

    still_used = settings.get_path("ref_audio_dir")  # A folder that the user chose. Its voices need no copy
    for place in places:
        if place != still_used:
            _copy_voices_from(place, in_use)


def _copy_voices_from(place: Path, in_use: set) -> None:
    texts = {voice["audio"]: voice["text"] for voices in load_voice_library(place).values() for voice in voices}
    copied = 0
    for audio in sorted(place.glob("*/*")):
        if audio.suffix.lower() not in (".flac", ".wav"):
            continue
        text_file = audio.with_suffix(".txt")
        if (
            _was_shipped(audio)
            and (not text_file.exists() or _was_shipped(text_file))
            and audio.name not in in_use
        ):
            continue
        target = user_voices_dir() / audio.parent.name.lower() / audio.name
        content = audio.read_bytes()
        if target.exists() and target.read_bytes() != content:
            log.warning(f"{audio} is not copied, because {target} is another voice with the same name")
            continue
        # The text first, so a voice never arrives without it. It can come from the text file of the whole group
        if str(audio) in texts and not target.with_suffix(".txt").exists():
            save_file(target.with_suffix(".txt"), texts[str(audio)])
        if not target.exists():
            save_file(target, content)
            copied += 1
    if copied:
        log.info(f"Copied {copied} voices from {place}")


def _name_remembered_voices(old_library: dict) -> list[dict]:
    """The voice memories of OmniVoice, with a file name for each voice.

    Before 3.1 only a number was remembered, such as elf_male|3. Numbers change when other voices are shipped.
    """
    memories = []
    for mode in ("retail", "static", "echoes"):
        memory = load_voice_memory(mode, "omnivoice")
        changed = False
        for entry in memory.values():
            if entry.get("voice_file"):
                continue
            category, _, number = entry["voice_id"].partition("|")
            voices = old_library.get(category, [])
            if number.isdecimal() and int(number) < len(voices):
                entry["voice_file"] = Path(voices[int(number)]["audio"]).name
                changed = True
        if changed:
            save_voice_memory(memory, mode, "omnivoice")
        memories.append(memory)
    return memories


@cache
def _shipped_voices() -> set[str]:
    lines = Path(__file__).with_name("shipped_voices_3.txt").read_text(encoding="utf-8").splitlines()
    return {line for line in lines if not line.startswith("#")}


def _was_shipped(path: Path) -> bool:
    """Whether 3.x or older shipped exactly this file. A shipped voice that the user recorded again is the user's own."""
    content = path.read_bytes()
    if path.suffix.lower() == ".txt":
        content = content.replace(b"\r\n", b"\n")  # Git on Windows can change the line ends
    name = f"{path.parent.name}/{path.name}".lower()
    return f"{hashlib.sha1(content).hexdigest()} {name}" in _shipped_voices()
