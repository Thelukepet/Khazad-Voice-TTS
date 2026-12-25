"""Runs a mode: waits for a trigger, takes a screenshot and has it read."""

# > Standard Library
import sys
import threading
import time
from pathlib import Path
from typing import Optional

# > Local Dependencies
from khazad.app.narrator import NarratorEngine
from khazad.quests.database import NPCDatabaseSQLite
from khazad.screen.grab import take_screenshot
from khazad.screen.layout import static_box_is_drawn
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger
from khazad.speech.base import explain
from khazad.speech.engines import get_tts_backend
from khazad.triggers import plugin
from khazad.triggers.keys import Keys, chosen_keys, label, listen
from khazad.triggers.script_log import watch_npc_file

log = setup_logger("MODES")

# After a click the quest window may open late, for example because the player first picks a quest from a list.
# Seconds to wait before each look at the screen: 10 in total
WAITS = (0.5, 1.0, 1.5, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0)
# Looking for a window of unknown size takes seconds, so only this look does it
SEARCHING_LOOK = 2

DETECTION = {
    "retail": "Finds the quest window anywhere on the screen",
    "echoes": "Finds the quest window anywhere on the screen. The NPC name must stay where you calibrated it",
    "static": "Reads the box you drew. The quest window must not move",
}

NOT_FOUND = {
    "retail": "Quest window not found. Is it open and fully visible?",
    "echoes": "Quest window not found. If it is open, check the calibration.",
    "static": "Nothing to read. Run the static calibration again.",
}

# The trigger of the read key. The other triggers are names of NPCs
READ_KEY = object()


def start_mode(mode: str, device: str, voice_mix: bool = False) -> None:
    """Load the voices and run ``retail``, ``static`` or ``echoes`` until the user closes the program."""
    try:
        voice_engine = get_tts_backend(device_choice=device)
        narrator = NarratorEngine(NPCDatabaseSQLite(), voice_engine, mode, voice_mix)
    except (Exception, SystemExit) as e:
        log.error(f"Initialization Failed: {explain(e)}")
        input("Press Enter to exit...")
        sys.exit(1)
    cfg = ConfigManager()
    max_age = cfg.get_int("TTSSettings", "npc_name_max_age", fallback=60)
    session = Session(mode, narrator, chosen_keys(mode), cfg.script_log_path, max_age)
    if voice_engine.notice:
        print(f"\n[PLEASE NOTE] {voice_engine.notice}")
    try:
        session.run()
    except KeyboardInterrupt:
        print("Exiting...")


class Session:
    """One mode that is running. The same routine for all modes; they differ in their keys and in what is read.

    The keys and the game's Script.log only note the newest trigger. ``run`` handles one trigger at a time, so
    a trigger that arrives during speech waits, and a newer one takes its place.

    Parameters
    ----------
    npc_name_max_age : int
        For so many seconds after a click, the read key uses the voice of that NPC.
    """

    def __init__(self, mode: str, narrator: NarratorEngine, keys: Keys, script_log: Path, npc_name_max_age: int = 60):
        self.mode = mode
        self.keys = keys
        self._npc_name_max_age = npc_name_max_age
        self._narrator = narrator
        self._script_log = script_log
        self._ended = threading.Event()

        self._lock = threading.Lock()  # For the next two, which other threads change
        self._waiting = None
        self._cancelled = False

        self._last_clicked = (None, 0.0)  # The last NPC and when
        self._last_read = ("", 0.0)  # The NPC of the last automatic reading and when it ended
        self._window_seen = False

    def run(self) -> None:
        """Wait for triggers and handle them, until ``stop()`` or Ctrl+C."""
        self._explain()
        follows_npcs = self.mode != "echoes"  # In Echoes the name is read from the screen
        if follows_npcs:
            plugin.update()
            threading.Thread(
                target=watch_npc_file,
                args=(self._npc_clicked, self._script_log),
                kwargs={"stop_event": self._ended},
                daemon=True,
            ).start()
        actions = [(self.keys.stop, self._stop_reading)]
        if self.keys.read:
            actions.append((self.keys.read, lambda: self._trigger(READ_KEY)))
        listeners = listen(actions)
        try:
            while not self._ended.is_set():
                trigger = self._next_trigger()
                if trigger is None:
                    time.sleep(0.1)
                    continue
                try:
                    self._handle(trigger)
                except Exception as exc:
                    log.exception(f"Reading failed: {exc}")
        finally:
            self._ended.set()
            listeners.stop()

    def stop(self) -> None:
        """End ``run``. Can be called from another thread."""
        self._ended.set()
        self._stop_reading()

    def _explain(self) -> None:
        print(f"\n[{self.mode.upper()} MODE STARTED]")
        print(f"Detection : {DETECTION[self.mode]}")
        if self.keys.automatic:
            print("Trigger   : Automatic, when you click an NPC (needs the 'getNPCName' plugin in the game)")
            print(f"Watching  : {self._script_log}")
        else:
            print(f"Trigger   : {label(self.keys.read)}")
        print()
        if self.keys.automatic:
            print("- Click an NPC and open a quest. It is read aloud.")
        if self.keys.read:
            print(f"- Press {label(self.keys.read)} to read the open quest window.")
        print(f"- Press {label(self.keys.stop)} to stop the voice.")
        if self.mode == "retail" and ConfigManager().get_str("TTSSettings", "quest_window_mode") == "static":
            print("- Retail finds the quest window itself. To use the box you drew, start Static mode.")
        if self.mode == "static" and not static_box_is_drawn():
            print("- You have not drawn a box yet. Close Khazad and run the static calibration first.")

    # --- Called by the keys and by the thread that follows Script.log ---

    def _npc_clicked(self, name: str) -> None:
        self._last_clicked = (name, time.time())
        log.info(f"NPC tracked from log: {name}")
        if self.keys.automatic:
            self._trigger(name)

    def _trigger(self, trigger) -> None:
        with self._lock:
            self._waiting = trigger

    def _stop_reading(self) -> None:
        with self._lock:
            self._waiting = None
            self._cancelled = True
        self._narrator.stop()

    # --- Handling a trigger ---

    def _next_trigger(self):
        with self._lock:
            trigger, self._waiting = self._waiting, None
            if trigger is not None:
                self._cancelled = False
        return trigger

    def _still_wanted(self) -> bool:
        return not self._interrupted()

    def _interrupted(self) -> bool:
        """There is something newer to do, or the user pressed the stop key."""
        return self._waiting is not None or self._cancelled or self._ended.is_set()

    def _handle(self, trigger) -> None:
        if trigger is READ_KEY:
            self._read_now()
        else:
            self._read_npc(trigger)
            if self._cancelled:
                # A plugin before version 0.2 writes the name again when the player clicks away
                self._last_read = (trigger, time.time())

    def _read_now(self) -> None:
        """Read the window that is open now."""
        print("Reading the quest window...")
        time.sleep(0.25)
        screenshot = take_screenshot()
        if screenshot is not None:
            name = None if self.mode == "echoes" else self._recent_npc()
            reading = self._narrator.read_aloud(screenshot, name, wanted=self._still_wanted)
            if reading.window_found:
                self._window_seen = True
            else:
                print(NOT_FOUND[self.mode])
            if reading.spoken and self.mode == "retail":
                # A follow-up quest in the same window is from the same NPC, also after a long text
                self._keep_recent(name)
        print("Ready.")

    def _recent_npc(self) -> Optional[str]:
        """The NPC that was clicked last. None after a while, because the window can be from someone else."""
        name, clicked = self._last_clicked
        age = time.time() - clicked
        if name and age <= self._npc_name_max_age:
            log.info(f"Using tracked NPC: {name}")
            return name
        if clicked:
            log.info(f"NPC name stale ({age:.1f}s old), falling back to narrator")
        return None

    def _keep_recent(self, name: Optional[str]) -> None:
        if name and name == self._last_clicked[0]:
            self._last_clicked = (name, time.time())

    def _read_npc(self, name: str) -> None:
        """Read the window that opens after a click on this NPC."""
        last_name, ended = self._last_read
        since = time.time() - ended
        if name == last_name and since < 2.0:
            # A click during the reading. A plugin before version 0.2 also writes the name when the target is lost
            log.info(f"Skipping stale trigger for '{name}' (same NPC played {since:.1f}s ago)")
            return

        log.info(f"Auto-trigger: NPC '{name}' detected")
        self._last_read = ("", 0.0)
        for look, wait in enumerate(WAITS):
            if not self._pause(wait):
                log.info(f"Stopped looking for the quest window of '{name}'")
                return
            screenshot = take_screenshot()
            if screenshot is None:
                continue
            # Once a window was found its size is known, and an NPC without a quest does not cost a search
            search = look == SEARCHING_LOOK and not self._window_seen
            reading = self._narrator.read_aloud(screenshot, name, search, self._still_wanted)
            self._window_seen = self._window_seen or reading.window_found
            if reading.spoken:
                self._last_read = (name, time.time())
                self._keep_recent(name)
            if reading.text:
                return
        log.info("Auto mode: no quest text found on screen after retries — skipping")
        if self._window_seen:
            log.info("Did you change the size of the game interface? Then start Khazad again.")

    def _pause(self, seconds: float) -> bool:
        """Wait. False when there is a reason to stop looking."""
        for _ in range(round(seconds / 0.1)):
            if self._interrupted():
                return False
            time.sleep(0.1)
        return not self._interrupted()
