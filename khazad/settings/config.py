"""The settings in config.ini, with a default for each."""

# > Standard Library
import configparser
import io
import os
import shutil
import sys
from pathlib import Path

# > Local Dependencies
from khazad.settings.files import read_text, save_file, set_aside
from khazad.settings.folders import SHIPPED, install_folder_of

DEFAULT_READ_KEY = "middle_mouse"  # In Echoes and Static. In Retail a clicked NPC starts the reading
DEFAULT_STOP_KEY = "f12"


# Singleton Metaclass
class SingletonMeta(type):
    _instances = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]


class ConfigManager(metaclass=SingletonMeta):
    """Central configuration manager for Khazad Voice TTS.

    ``USER_DATA_DIR`` holds everything that belongs to the user: settings, calibration, own voices,
    NPC corrections, voice memory and downloaded models. Shipped files are found with :meth:`get_path`.
    """

    # --- Cross-platform user data directory ---
    USER_DATA_DIR = Path.home() / ".khazad-voice-tts"

    def __init__(self):
        self.config = configparser.ConfigParser()
        self.base_dir = self._find_project_root()

        # Ensure user data directory exists
        self.USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

        self.config_path = self.USER_DATA_DIR / "config.ini"
        self.config = configparser.ConfigParser()

        self._cached_device = None
        self._cached_tesseract_cmd = None

        # Read existing user config first (if any)
        self.config = self._read_saved() or self.config

        # Fill in any missing keys with defaults (never overwrites)
        self._load_memory_defaults()

        # Persist to disk so new defaults are visible to the user
        self._save(self.config)

    def _read_saved(self) -> configparser.ConfigParser | None:
        """The settings on disk, or None when there are none. A broken file is set aside."""
        if not self.config_path.exists():
            return None
        saved = configparser.ConfigParser()
        try:
            saved.read_string(read_text(self.config_path))
        except (configparser.Error, UnicodeDecodeError) as error:
            set_aside(self.config_path, error)
            return None
        return saved

    def _save(self, settings: configparser.ConfigParser) -> None:
        text = io.StringIO()
        settings.write(text)
        save_file(self.config_path, text.getvalue())

    def change(self, section: str, values: dict[str, object]) -> None:
        """Change these values, here and on disk. All other values on disk stay as they are.

        The file is read again first, because another window of the program may have saved in the meantime.
        """
        saved = self._read_saved() or self.config
        for settings in (self.config, saved):
            if not settings.has_section(section):
                settings.add_section(section)
            for key, value in values.items():
                settings.set(section, key, str(value))
        self._save(saved)

    def remove(self, section: str, keys: list[str]) -> None:
        """Remove these keys, here and on disk."""
        saved = self._read_saved() or self.config
        for settings in (self.config, saved):
            for key in keys:
                if settings.has_section(section):
                    settings.remove_option(section, key)
        self._save(saved)

    def get_path(self, key: str) -> Path:
        """Where the shipped files of this kind are: in the package, unless the user chose another place."""
        paths = self.paths
        if not paths.get(key) or install_folder_of(key, paths):
            return SHIPPED[key]
        return Path(paths[key])

    @property
    def paths(self) -> dict[str, str]:
        """The section Paths, as it is in the file."""
        return dict(self.config["Paths"]) if self.config.has_section("Paths") else {}

    @staticmethod
    def _find_project_root() -> Path:
        """Walk up from this file until we find the project root (has pyproject.toml)."""
        current = Path(__file__).resolve().parent
        while current != current.parent:
            if (current / "pyproject.toml").exists():
                return current
            current = current.parent
        # Fallback if pyproject.toml was removed or we're in a weird environment
        return Path(__file__).resolve().parent.parent.parent

    @property
    def script_log_path(self) -> Path:
        """The Script.log of the game: the one in the settings, or the found one when the setting is outdated.

        The settings keep the path of the first start, and the Documents folder may have moved since. A game folder in
        ``~/Documents`` proves nothing when Documents is elsewhere: it was left behind, or 3.x put the plugin there.
        """
        saved = Path(self.get_str("DefaultRetailMode", "plugin_script_log_path"))
        found = Path(self._detect_script_log_path())
        outdated = saved == self._in_home_documents() or not saved.parent.is_dir()
        return found if outdated and found.parent.is_dir() else saved

    @staticmethod
    def _in_home_documents() -> Path:
        return Path.home() / "Documents" / "The Lord of the Rings Online" / "Script.log"

    def _detect_script_log_path(self) -> str:
        """Resolve the LOTRO Script.log path for the current platform.

        On Windows, the Documents folder can be relocated (e.g. to ``D:\\Documents``).
        This method reads the actual location from the Windows registry and falls
        back to ~/Documents on other platforms.
        """
        lotro_rel = os.path.join("The Lord of the Rings Online", "Script.log")

        if sys.platform != "win32":
            return str(self._in_home_documents())

        # Try to read the real Documents folder from the Windows registry.
        doc_dirs: list[str] = []
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as key:
                docs_raw, _ = winreg.QueryValueEx(key, "Personal")
                docs = os.path.expandvars(docs_raw)
                doc_dirs.append(docs)

                # If the resolved path exists, check for Script.log inside it.
                candidate = os.path.join(docs, lotro_rel)
                if os.path.exists(candidate):
                    return candidate
        except Exception:
            pass

        # Fallback to the registry-resolved Documents dir (even if Script.log
        # doesn't exist there yet) or finally to ~/Documents.
        if doc_dirs:
            return os.path.join(doc_dirs[0], lotro_rel)

        return str(self._in_home_documents())

    def _load_memory_defaults(self):
        """
        Populates missing config keys with sensible defaults.

        Uses ``setdefault`` so existing user values are never overwritten —
        only keys that are absent from the INI file receive a default.
        """

        defaults: dict[str, dict[str, str]] = {
            # Detection settings
            "Detection": {
                "base_resolution_x": "2560",
                "base_resolution_y": "1440",
                "template_threshold": "0.7",
            },
            # Layout offsets for retail mode
            "DefaultRetailMode": {
                "plugin_script_log_path": self._detect_script_log_path(),
                "layout_corner_offset_x": "11",
                "layout_corner_offset_y": "10",
                "layout_padding_intersect_x": "-10",
                "layout_padding_icon_y": "17",
            },
            # Layout offsets for echoes mode
            "DefaultRetailOffsets": {
                "body_left_margin": "11",
                "body_top_margin": "10",
                "body_right_padding": "0",
                "body_bottom_padding": "0",
            },
            # TTS settings
            "TTSSettings": {
                "sample_rate": "24000",
                "default_volume": "0.4",
                "omnivoice_volume": "0.5",
                "tts_speed": "1.1",
                "tts_wave_steps": "16",
                "quest_window_box_x": "555",
                "quest_window_box_y": "380",
                "quest_window_width": "425",
                "quest_window_height": "539",
                "npc_name_max_age": "60",
                "omnivoice_chunk_size": "2",
                "narrator_voice_file": "narrator_1.flac",
            },
            # Keys and mouse buttons, see khazad/triggers/keys.py. In retail an NPC click reads, so no read key is needed
            "Keys": {
                "automatic_reading": "True",  # Only in retail
                "retail_read_key": "",
                "echoes_read_key": DEFAULT_READ_KEY,
                # Version 3 saved the key from static calibration under another name, and never used it
                "static_read_key": self.config.get(
                    "TTSSettings", "quest_trigger_key", fallback=DEFAULT_READ_KEY, raw=True
                ),
                "stop_key": DEFAULT_STOP_KEY,
            },
            # Player identity - used to resolve ${PLAYER}/${RACE}/${CLASS}
            # placeholders in database quest text when OCR extraction fails.
            "PlayerIdentity": {
                "character_name": "",
                "character_race": "",
                "character_class": "",
                "character_gender": "",  # Male, Female, or empty
            },
            # OCR settings
            "OCRSettings": {
                "tesseract_cmd": "auto",  # Default to auto-discovery
            },
            # LOG settings
            "LogSettings": {
                "log_level": "INFO",
                "debug_template_scores": "False",
            },
        }

        for section, values in defaults.items():
            if not self.config.has_section(section):
                self.config.add_section(section)
            for key, value in values.items():
                if not self.config.has_option(section, key):
                    self.config.set(section, key, value.replace("%", "%%"))

    def get_int(self, section: str, key: str, fallback: int = 0) -> int:
        """Helper to safely grab integers from the config."""
        return self.config.getint(section, key, fallback=fallback)

    def get_str(self, section: str, key: str, fallback: str = "") -> str:
        """Helper to safely grab strings from the config."""
        return self.config.get(section, key, fallback=fallback)

    def get_bool(self, section: str, key: str, fallback: bool = False) -> bool:
        """Helper to safely grab booleans from the config."""
        return self.config.getboolean(section, key, fallback=fallback)

    def get_float(self, section: str, key: str, fallback: float = 0.0) -> float:
        """Helper to safely grab floats from the config."""
        return self.config.getfloat(section, key, fallback=fallback)

    @property
    def device(self) -> str:
        """
        Get the device to use for TTS.
        """
        if self._cached_device is not None:
            return self._cached_device

        user_pref = self.config.get("System", "device", fallback="auto").lower()

        if user_pref == "auto":
            try:
                import torch

                self._cached_device = "cuda" if torch.cuda.is_available() else "cpu"
            except ImportError:
                self._cached_device = "cpu"
        else:
            self._cached_device = user_pref

        return self._cached_device

    @device.setter
    def device(self, new_device: str):
        """
        Set the device to use for TTS.
        """
        valid_devices = ["auto", "cuda", "cpu"]
        if new_device.lower() not in valid_devices:
            raise ValueError(f"Device must be one of {valid_devices}")

        self.change("System", {"device": new_device.lower()})
        self._cached_device = None

    @property
    def tesseract_cmd(self) -> str:
        """
        Getter for the Tesseract executable path.
        If set to 'auto' in the config, it attempts to find it dynamically.
        """
        if self._cached_tesseract_cmd is not None:
            return self._cached_tesseract_cmd

        user_pref = self.config.get("OCRSettings", "tesseract_cmd", fallback="auto")

        if user_pref.lower() == "auto":
            if sys.platform == "linux":
                self._cached_tesseract_cmd = r"tesseract"
            else:
                # Windows search logic
                possible_paths = [
                    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
                    os.path.expanduser(
                        r"~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"
                    ),
                ]

                # Otherwise the one on the PATH. Without that, the first place, which then shows in the error
                self._cached_tesseract_cmd = shutil.which("tesseract") or possible_paths[0]

                for p in possible_paths:
                    if os.path.exists(p):
                        self._cached_tesseract_cmd = p
                        break
        else:
            # The user manually provided a path in the INI file
            self._cached_tesseract_cmd = user_pref

        return self._cached_tesseract_cmd

    @tesseract_cmd.setter
    def tesseract_cmd(self, new_cmd: str):
        """Allows updating the path dynamically from a GUI"""
        self.change("OCRSettings", {"tesseract_cmd": new_cmd})
        self._cached_tesseract_cmd = None  # Reset cache so it loads the new path
