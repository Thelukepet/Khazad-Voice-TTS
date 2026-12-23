"""The game plugin that writes NPC names to Script.log: installing it and keeping it up to date.

Only the two files of this plugin are written. Its maker has more plugins, and they share the folder ``Dt192``.
"""

import re
from pathlib import Path

from khazad.settings.config import ConfigManager
from khazad.settings.files import read_text, save_file
from khazad.settings.folders import ASSETS
from khazad.settings.logs import setup_logger

log = setup_logger("PLUGIN")

SHIPPED = ASSETS / "plugins" / "Dt192"
DESCRIPTION = Path("getNPCName.plugin")
CODE = Path("getNPCName", "Main.lua")


def install() -> Path:
    """Put the plugin in the game folder. Returns the folder it is in."""
    folder = _installed_folder()
    # The description holds the version, so it goes last. After a failure halfway the next start tries again
    for file in (CODE, DESCRIPTION):
        save_file(folder / file, (SHIPPED / file).read_bytes())
    return folder


def update() -> None:
    """Replace an installed plugin that is older than the shipped one. Never stops the program."""
    try:
        installed = installed_version()
        if installed is None or installed >= shipped_version():
            return
        folder = install()
    except (OSError, UnicodeDecodeError) as error:
        log.warning(f"The game plugin could not be updated: {error}")
        return
    print(f"The game plugin in {folder} was updated. Restart the game to use the new version.")


def installed_version() -> tuple[int, ...] | None:
    """The version in the game folder, or None when it is not installed."""
    return _version(_installed_folder() / DESCRIPTION)


def shipped_version() -> tuple[int, ...]:
    return _version(SHIPPED / DESCRIPTION)


def _installed_folder() -> Path:
    """The folder of the plugin, beside the Script.log that the game writes."""
    return _find_any_capitals(ConfigManager().script_log_path.parent, "plugins") / "Dt192"


def _find_any_capitals(folder: Path, name: str) -> Path:
    """``name``, in small letters, in this folder, with the capitals it has on disk. Under Linux ``Plugins`` is another folder."""
    if folder.is_dir():
        for path in folder.iterdir():
            if path.name.lower() == name:
                return path
    return folder / name


def _version(description: Path) -> tuple[int, ...] | None:
    """The version in a ``.plugin`` file, or None when there is no such file or no version in it."""
    if not description.exists():
        return None
    found = re.search(r"<Version>\s*(\d+(?:\.\d+)*)\s*</Version>", read_text(description))
    return tuple(int(part) for part in found[1].split(".")) if found else None
