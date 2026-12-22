"""Follows Script.log, where the game plugin writes the name of each NPC the player clicks."""

import os
import time

from khazad.settings.logs import setup_logger

log = setup_logger("WATCHER")


def watch_npc_file(callback, log_path: str, ready_event=None):
    """
    Tails the LOTRO script.log. When a new line appears, triggers callback.

    Parameters
    ----------
    callback : function
        Function to call with the new line text.
    log_path : str
        Path to the script.log file.
    ready_event : threading.Event, optional
        Event to set when the watcher is ready.
    """
    while not os.path.exists(log_path):
        log.warning(f"Log file {log_path} not found - waiting...")
        time.sleep(2)

    last_size = os.path.getsize(log_path)
    if ready_event is not None:
        ready_event.set()

    log.info(f"Watching: {log_path}")

    while True:
        try:
            if not os.path.exists(log_path):
                time.sleep(1)
                continue
            size = os.path.getsize(log_path)
            if size > last_size:
                with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
                    f.seek(last_size)
                    new_lines = f.readlines()
                last_size = size
                for line in new_lines:
                    name = line.strip()
                    if name:
                        log.info(f"New NPC detected: {name}")
                        callback(name)
        except Exception as exc:
            log.exception(f"Watcher error: {exc}")
