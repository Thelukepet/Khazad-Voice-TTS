"""Runs a mode: waits for a trigger, takes a screenshot and has it read."""

# > Standard Library
import sys
import threading
import time
from threading import Event

# > Local Dependencies
from khazad.app.narrator import NarratorEngine
from khazad.quests.database import NPCDatabaseSQLite
from khazad.reading.reader import NOBODY_CLICKED
from khazad.screen.grab import take_screenshot
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger
from khazad.speech.engines import get_tts_backend
from khazad.triggers import plugin
from khazad.triggers.keys import on_read_key, on_stop_key
from khazad.triggers.script_log import watch_npc_file

log = setup_logger("MODES")

# Shared events for cross-thread signaling
capture_trigger = Event()  # Echoes mode: middle-click
retail_capture_trigger = Event()  # Retail static mode: middle-click


class EngineStartup:
    """
    TTS Engine startup handler
    """

    def __init__(self, mode: str, device: str, voice_mix: bool = False):
        self.mode = mode
        self.device = device
        self.voice_mix = voice_mix

        cfg = ConfigManager()
        self.npc_name_max_age = cfg.get_int(
            "TTSSettings", "npc_name_max_age", fallback=60
        )
        self.script_log = str(cfg.script_log_path)

        try:
            db = NPCDatabaseSQLite()
            tts = get_tts_backend(device_choice=self.device)
        except Exception as e:
            log.error(f"Initialization Failed: {e}")
            input("Press Enter to exit...")
            sys.exit(1)

        self.engine = NarratorEngine(db, tts, mode=self.mode, voice_mix=self.voice_mix)
        self.kb_listener = on_stop_key(self.engine.stop)

        if self.mode == "retail":
            self.start_retail()
        elif mode == "static":
            self.start_static()
        elif mode == "echoes":
            self.start_echoes()
        else:
            raise ValueError("Could not determine mode.")

    def start_retail(self):
        """
        Starts in retail mode (Template matching + Log watcher trigger).

        Quest window is found via template matching at any screen position.
        TTS triggers automatically when the log watcher detects a new NPC
        in Script.log (requires getNPCNames plugin installed in LOTRO).

        Returns
        -------
        None
        """
        print("\n[RETAIL MODE STARTED]")
        print(f"Window Mode: {self.mode.upper()}")
        print("Detection : Template matching (finds window anywhere)")
        print("Trigger   : Automatic (NPC appears in Script.log)")
        print(f"Watching  : {self.script_log}")
        print()
        print("1. Ensure 'getNPCNames' plugin is installed.")
        print("2. Open a quest dialog with any NPC.")
        print("3. Press F12 to STOP current playback.")
        plugin.update()

        # Track last played NPC to skip stale log entries that
        # accumulated in Script.log during a previous playback.
        _last_played = {"name": "", "time": 0.0}
        window_seen = False

        def npc_found_callback(npc_name):
            nonlocal window_seen
            # Skip stale duplicate: same NPC played within the last 2 seconds.
            # Clicking the NPC again during playback writes its name again, and a
            # plugin before version 0.2 also does when the target is lost.
            now = time.time()
            if (
                npc_name == _last_played["name"]
                and _last_played["time"] > 0
                and now - _last_played["time"] < 2.0
            ):
                log.info(
                    f"Skipping stale trigger for '{npc_name}' "
                    f"(same NPC played {now - _last_played['time']:.1f}s ago)"
                )
                return

            log.info(f"Auto-trigger: NPC '{npc_name}' detected")

            # Retry screen capture up to 3 times to give the game
            # time to render the quest window after the NPC click.
            # Every attempt takes a new screenshot and reads it, and
            # only a SUCCESSFUL playback may stamp _last_played —
            # stamping on failure made the stale-skip eat the real
            # follow-up triggers for that NPC (phantom "played 0.0s ago").
            played = False
            for attempt in range(3):
                time.sleep(0.5 + attempt * 0.5)
                screenshot = take_screenshot()
                if screenshot is None:
                    if attempt < 2:
                        log.info(f"Screen grab failed, retrying ({attempt + 2}/3)...")
                    continue
                # The window may still have to open, so the slow search waits for the last attempt. Once a window
                # was found the size is known, and an NPC without a quest does not cost a search.
                search = attempt == 2 and not window_seen
                reading = self.engine.read_aloud(screenshot, npc_name, search=search)
                window_seen = window_seen or reading.window_found
                if reading.text:
                    played = True
                    break
                if attempt < 2:
                    problem = "No text read" if reading.window_found else "Quest window not found"
                    log.info(f"{problem}, retrying ({attempt + 2}/3)...")

            if played:
                # read_aloud blocked until playback finished —
                # only now is the timestamp valid for stale-skip
                _last_played["name"] = npc_name
                _last_played["time"] = time.time()
            else:
                log.info(
                    "Auto mode: no quest text found on screen "
                    "after retries — skipping"
                )
                if window_seen:
                    log.info("Did you change the size of the game interface? Then start Khazad again.")
                # Do NOT stamp _last_played on failure: the next log
                # entry for this NPC is a legitimate new trigger.
                # Instead, clear the name so a quick re-trigger is not
                # compared against the previous NPC's timestamp.
                _last_played["name"] = ""
                _last_played["time"] = 0.0

        watcher_thread = threading.Thread(
            target=watch_npc_file,
            args=(npc_found_callback, self.script_log),
            daemon=True,
        )
        watcher_thread.start()

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("Exiting...")

    def start_echoes(self):
        """
        Starts in echoes mode (...).

        Returns
        -------
        None
        """
        # ----- ECHOES MODE -----
        print("\n[ECHOES MODE STARTED]")
        print("1. Open Quest Window.")
        print("2. MIDDLE CLICK to narrate.")
        print("3. Press F12 to STOP current playback.")

        listener = on_read_key(capture_trigger.set)

        try:
            while True:
                if capture_trigger.is_set():
                    capture_trigger.clear()
                    print("Capturing...")
                    time.sleep(0.25)

                    screenshot = take_screenshot()
                    if (
                        screenshot is not None
                        and not self.engine.read_aloud(screenshot).window_found
                    ):
                        print("Capture failed. Check calibration.")

                    print("Ready.")
                time.sleep(0.1)
        except KeyboardInterrupt:
            listener.stop()
            self.kb_listener.stop()

    def start_static(self):
        """
        Starts in static mode (fixed coordinates + hotkey trigger).

        Quest window is assumed to be at QUEST_WINDOW_BOX coordinates.
        User must NOT move the quest window after calibration.
        Capture is triggered by the hotkey (middle mouse button).
        A background NPC log watcher tracks the most recent NPC name
        for correct voice resolution - but it does NOT trigger capture.

        Returns
        -------
        None
        """

        print("Detection : Static coordinates (window must not move)")
        print("Trigger   : Manual (middle mouse button)")
        print()
        print("1. Press MIDDLE MOUSE to read quest text.")
        print("2. Press F12 to STOP current playback.")
        plugin.update()

        listener = on_read_key(retail_capture_trigger.set)

        # --- NPC name tracking (voice resolution only, not a trigger) ---
        npc_tracking = {"name": NOBODY_CLICKED, "time": 0.0}

        def npc_log_callback(name: str):
            npc_tracking["name"] = name
            npc_tracking["time"] = time.time()
            log.info(f"NPC tracked from log: {name}")

        watcher_thread = threading.Thread(
            target=watch_npc_file,
            args=(npc_log_callback, self.script_log),
            daemon=True,
        )
        watcher_thread.start()
        # ----------------------------------------

        try:
            while True:
                if retail_capture_trigger.is_set():
                    retail_capture_trigger.clear()
                    print("Manual capture triggered...")
                    time.sleep(0.25)

                    screenshot = take_screenshot()
                    if screenshot is not None:
                        # Resolve NPC name from the log (with staleness check)
                        if (
                            npc_tracking["name"] != NOBODY_CLICKED
                            and time.time() - npc_tracking["time"]
                            <= self.npc_name_max_age
                        ):
                            npc_name = f"{npc_tracking['name']}"
                            log.info(f"Using tracked NPC: {npc_name}")
                        else:
                            npc_name = NOBODY_CLICKED
                            if npc_tracking["time"] > 0:
                                log.info(
                                    "NPC name stale (%.1fs old), "
                                    "falling back to narrator",
                                    time.time() - npc_tracking["time"],
                                )
                        self.engine.read_aloud(screenshot, npc_name)

                    print("Ready.")
                time.sleep(0.1)
        except KeyboardInterrupt:
            listener.stop()
            print("Exiting...")
