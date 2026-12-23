"""The read key and the stop key: which ones the user chose, and waiting for them."""

from dataclasses import dataclass
from typing import Callable, Iterable

from pynput import keyboard, mouse

from khazad.settings.config import DEFAULT_READ_KEY, DEFAULT_STOP_KEY, ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("KEYS")

# What pynput calls the mouse buttons: under Windows, and under Linux where that differs. The left button is not here:
# it plays the game, so every click would do something.
_MOUSE = {
    "middle_mouse": ("middle",),
    "right_mouse": ("right",),
    "mouse4": ("x1", "button8"),
    "mouse5": ("x2", "button9"),
}
_FUNCTION_KEYS = [f"f{number}" for number in range(1, 21)]
_OTHER_KEYS = [
    "insert", "delete", "home", "end", "page_up", "page_down", "pause", "scroll_lock", "num_lock", "print_screen",
    "menu", "space", "tab", "enter", "backspace", "esc", "caps_lock", "up", "down", "left_arrow", "right_arrow",
]  # fmt: skip
_ARROWS = {"left": "left_arrow", "right": "right_arrow"}  # In a setting, "left" and "right" are about the mouse
_ALSO_CALLED = {"middle": "middle_mouse", "right": "right_mouse"}

# Voice Lab shows these. Letters and other single characters are allowed too
OFFERED = [*_MOUSE, *_FUNCTION_KEYS[:12], *_OTHER_KEYS[:9]]


@dataclass(frozen=True)
class Keys:
    """What starts and stops the reading in one mode.

    Attributes
    ----------
    read, stop : str
        Names of keys or mouse buttons. ``read`` is empty when only a clicked NPC starts a reading.
    automatic : bool
        A clicked NPC starts a reading. Only in retail.
    """

    read: str
    stop: str
    automatic: bool


def key_name(typed: str) -> str | None:
    """The name of the key or mouse button that the user means. None when there is no such key."""
    name = typed.strip().lower()
    if len(name) == 1:
        return name if name.isprintable() and name != "%" else None  # % has a meaning in config.ini
    name = name.replace(" ", "_").replace("-", "_")
    name = _ALSO_CALLED.get(name, name)
    return name if name in _MOUSE or name in _FUNCTION_KEYS or name in _OTHER_KEYS else None


def label(name: str) -> str:
    """The name as a user reads it, such as ``MIDDLE MOUSE``."""
    return name.replace("_", " ").upper()


def chosen_keys(mode: str) -> Keys:
    """The keys for ``retail``, ``static`` or ``echoes``. A key that cannot be used is reported and gets its default."""
    automatic = mode == "retail" and automatic_reading()
    default = "" if automatic else DEFAULT_READ_KEY
    read = _chosen(f"{mode}_read_key", default)
    stop = _chosen("stop_key", DEFAULT_STOP_KEY)
    if read == stop:
        reads = f"{label(default)} reads" if default else "only a click on an NPC reads"
        log.warning(
            f"{label(stop)} cannot both read and stop. Now {reads} and {label(DEFAULT_STOP_KEY)} stops. {_WHERE}"
        )
        read, stop = default, DEFAULT_STOP_KEY
    return Keys(read, stop, automatic)


_WHERE = "Change this in Voice Lab, tab Configuration."


def saved_key(key: str) -> str:
    """What is in the settings, also when it is not a key that can be used."""
    return ConfigManager().config.get("Keys", key, fallback="", raw=True).strip()


def _chosen(setting: str, default: str) -> str:
    typed = saved_key(setting)
    name = key_name(typed)
    if typed and name is None:
        log.warning(f"There is no key '{typed}' for {setting}. Using {label(default) or 'no key'}. {_WHERE}")
    return name or default


def automatic_reading() -> bool:
    """Whether a clicked NPC starts a reading in retail."""
    typed = saved_key("automatic_reading")
    automatic = ConfigManager().config.BOOLEAN_STATES.get(typed.lower())
    if typed and automatic is None:
        log.warning(f"automatic_reading is '{typed}', and must be True or False. Using True. {_WHERE}")
    return automatic is not False


def ask_read_key(mode: str) -> str:
    """Ask until the answer is a key that can be used."""
    stop = chosen_keys(mode).stop
    print("\n" + "=" * 60)
    print("  READ KEY")
    print("=" * 60)
    print("\nWhich key or mouse button should read the quest text?")
    print(f"\n  - Press Enter for the {label(DEFAULT_READ_KEY)} button (recommended)")
    print("  - Or type a key, such as f8, insert, page up or t")
    print("  - Or type a mouse button: middle, right, mouse4 or mouse5")
    print("\nA letter also starts a reading when you type it in the chat.")
    while True:
        answer = input("\nRead key: ").strip()
        name = key_name(answer) if answer else DEFAULT_READ_KEY
        if name is None:
            print(f"There is no key '{answer}' to choose. The left mouse button and keys like Ctrl cannot be used.")
        elif name == stop:
            print(f"{label(name)} already stops the voice. Choose another key.")
        else:
            return name


class Listeners:
    """Waits for keys and mouse buttons until ``stop()``."""

    def __init__(self, running: list):
        self._running = running

    def stop(self) -> None:
        for listener in self._running:
            listener.stop()


def listen(actions: Iterable[tuple[str, Callable[[], None]]]) -> Listeners:
    """Call the function that goes with a key each time that key is used.

    A keyboard key counts when it is released, because a key that is held down is pressed many times.
    The mouse is only followed when one of the keys is a mouse button.
    """
    actions = dict(actions)

    def on_release(key):
        _call(actions, _name_of(key))

    def on_click(_x, _y, button, pressed):
        if pressed:
            _call(actions, next((name for name, names in _MOUSE.items() if button.name in names), None))

    running = []
    if any(name not in _MOUSE for name in actions):
        running.append(keyboard.Listener(on_release=on_release))
    if any(name in _MOUSE for name in actions):
        running.append(mouse.Listener(on_click=on_click))
    for listener in running:
        listener.start()
    return Listeners(running)


def _call(actions: dict[str, Callable[[], None]], name: str | None) -> None:
    if name in actions:
        actions[name]()


def _name_of(key) -> str | None:
    if isinstance(key, keyboard.Key):
        return _ARROWS.get(key.name, key.name)
    char = getattr(key, "char", None)
    return char.lower() if char else None
