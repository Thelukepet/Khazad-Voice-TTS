"""Where files are: the shipped ones in the package, the user's own in the user folder.

An update replaces the shipped files, so nothing is ever written there. It never touches the user folder.
"""

from collections.abc import Mapping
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
    "data_dir": Path("data"),  # Nothing reads this one
    "ref_audio_dir": Path("data", "reference_audio"),
    "templates_dir": Path("templates"),
    "npc_data_path": Path("data", "npc_data.csv"),
    "quests_xml_path": Path("data", "quests.xml"),
    "quest_labels_xml_path": Path("data", "quest_dialogue.xml"),
}


# In config.ini: "copied", or "incomplete" when files of 3.x could not be read
MIGRATION = ("Migration", "files_of_version_3")


def install_folder_of(key: str, paths: Mapping[str, str]) -> Path | None:
    """The 3.x install folder that a path in config.ini belongs to, or None when the user chose the path.

    The folder may be moved, removed or emptied since. It is still known then, because 3.x wrote at least four paths in
    the same folder. A path that stands alone is the user's choice, also when its drive is not connected.
    """
    folder = _folder_above(key, paths)
    if folder is None:
        return None
    together = sum(_folder_above(other, paths) == folder for other in PLACES_IN_3)
    return folder if together >= 3 or (folder / "main.py").exists() else None


def _folder_above(key: str, paths: Mapping[str, str]) -> Path | None:
    """The folder in which 3.x would have this file, when the path ends as 3.x wrote it."""
    path, place = Path(paths.get(key) or ""), PLACES_IN_3[key]
    depth = len(place.parts)
    if len(path.parts) <= depth or Path(*path.parts[-depth:]) != place:
        return None
    return path.parents[depth - 1]
