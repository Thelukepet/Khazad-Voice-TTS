"""Where files are: the shipped ones in the package, the user's own in the user folder.

An update replaces the shipped files, so nothing is ever written there. It never touches the user folder.
"""

from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"

# The keys in the section Paths of config.ini. They are only in the file when the user chose another place
SHIPPED = {
    "ref_audio_dir": ASSETS / "voices",
    "templates_dir": ASSETS / "templates",
    "npc_data_path": ASSETS / "database" / "npc_data.csv",
    "quests_xml_path": ASSETS / "database" / "quests.xml",
    "quest_labels_xml_path": ASSETS / "database" / "quest_dialogue.xml",
}

# Up to 3.x these were in the install folder, and config.ini always held their full path
PLACES_IN_3 = {
    "ref_audio_dir": Path("data", "reference_audio"),
    "templates_dir": Path("templates"),
    "npc_data_path": Path("data", "npc_data.csv"),
    "quests_xml_path": Path("data", "quests.xml"),
    "quest_labels_xml_path": Path("data", "quest_dialogue.xml"),
}


def install_folder_of(key: str, value: str) -> Path | None:
    """The 3.x install folder that a path in config.ini belongs to, or None when the user chose the path.

    A path to nowhere counts as written by 3.x too: the install folder was moved or removed since.
    """
    path, place = Path(value), PLACES_IN_3[key]
    depth = len(place.parts)
    if len(path.parts) <= depth or Path(*path.parts[-depth:]) != place:
        return None
    folder = path.parents[depth - 1]
    return folder if (folder / "main.py").exists() or not path.exists() else None
