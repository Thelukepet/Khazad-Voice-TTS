"""Makes speech for each sentence and plays it, while later sentences are being made."""

import itertools
import queue
import threading
import time
from typing import Callable, List, NamedTuple, Optional, Tuple

import numpy as np

from khazad.reading.quest_text import QuestText, QuestTextLine, tag_quoted_lines
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger
from khazad.speech.base import explain, is_silent
from khazad.speech.playback import play_audio, stop_audio
from khazad.voices.selection import VoiceSelection

log = setup_logger("SPEECH")

# After so many clips in a row without sound, the rest of the text will not work either
MOST_FAILURES = 3
# Seconds the voice engine may spend on one clip. A slow PC needs a while, so only a real hang takes longer
LONGEST_WAIT = 120


class Clip(NamedTuple):
    """One or more sentences that are spoken in one go."""

    text: str
    lines: List[QuestTextLine]
    audio: Optional[np.ndarray] = None
    error: str = ""


class Speaker:
    """Speaks quest text.

    Attributes
    ----------
    audio_queue : queue.Queue
        Speech that is made but not played yet.
    stop_event : threading.Event
        Set when the user wants silence.
    """

    def __init__(self, tts_backend, voice_mix: bool = False):
        self.tts = tts_backend
        self.voice_mix = voice_mix
        self.backend_id = getattr(tts_backend, "backend_id", "omnivoice")
        self.audio_queue = queue.Queue()
        self.stop_event = threading.Event()
        self._engine_in_use = threading.Lock()
        self._busy_since = None  # When the voice engine began with its present clip

    def stop(self):
        """
        Immediate stop: Wipes the queue, kills the producer, and kills audio hardware.
        """
        log.info("Stop requested. Interrupting playback...")

        # 1. Signal threads to stop
        self.stop_event.set()

        # 2. Kill the active audio stream immediately
        stop_audio()

        # 3. Wipe the pending queue
        with self.audio_queue.mutex:
            self.audio_queue.queue.clear()

        log.info("Audio queue wiped and playback stopped.")

    def speak(
        self, quest_text: QuestText, voice_selection: VoiceSelection, wanted: Callable[[], bool] = lambda: True
    ) -> bool:
        """
        Starts the audio generation and playback pipeline.

        Uses a Producer-Consumer model with dual-voice support:
        - Quoted text (NPC dialogue) uses the NPC's voice.
        - Non-quoted text (narration) uses the narrator voice.

        Parameters
        ----------
        quest_text : QuestText
            The quest text model containing parsed lines.
        voice_selection : VoiceSelection
            The voice selection object for the NPC.
        wanted : callable
            Says whether this text must still be spoken.

        Returns
        -------
        bool
            False when the text was not wanted any more, so nothing was spoken.
        """
        # Its own queue and event: the voice engine may still be busy with a sentence of a speech that was stopped.
        # Made before asking, so a stop is seen either by ``wanted`` or by this event.
        clips = self.audio_queue = queue.Queue()
        stopped = self.stop_event = threading.Event()
        if not wanted():
            log.info("Not spoken: stopped, or there is something newer to read")
            return False

        npc_voice_id = voice_selection.voice_id

        # --- Voice Mix (Experimental) ---
        # When enabled, quoted dialogue uses the NPC voice and narration
        # uses a separate narrator voice.  When disabled, all lines use
        # the NPC voice (stable behaviour).
        if self.voice_mix:
            tag_quoted_lines(quest_text)
            narrator_voice_id, _ = self.tts.pick_narrator_voice()

            quoted_count = sum(1 for line in quest_text.lines if line.is_quoted)
            narrator_count = len(quest_text.lines) - quoted_count
            log.info(
                f"[VOICE MIX] Lines: {quoted_count} quoted (NPC) / "
                f"{narrator_count} narration | NPC voice={voice_selection.category}"
            )
        else:
            narrator_voice_id = None

        def _voice_for_line(line: QuestTextLine) -> str:
            """Return the appropriate voice ID for a line."""
            if not self.voice_mix:
                return npc_voice_id
            return npc_voice_id if line.is_quoted else narrator_voice_id

        # A loose mark at the start of the text has nothing to say, and would count as an error
        lines = [line for line in quest_text.lines if any(map(str.isalnum, line.text))]
        threading.Thread(
            target=self._make_clips, args=(self._groups(lines, _voice_for_line), clips, stopped), daemon=True
        ).start()

        log.info(
            f"Playback started: NPC={voice_selection.npc_name} | Voice={voice_selection.category}"
        )
        self._play_clips(clips, stopped)
        stopped.set()  # After an error the thread above may still be making speech
        log.info("Playback ended")
        return True

    def _groups(
        self, lines: List[QuestTextLine], voice_for: Callable[[QuestTextLine], str]
    ) -> List[Tuple[str, List[QuestTextLine]]]:
        """The lines that are made in one go, with their voice. Only OmniVoice takes several lines at once."""
        size = 1
        if self.backend_id == "omnivoice":
            size = ConfigManager().get_int("TTSSettings", "omnivoice_chunk_size", fallback=2)
        groups = []
        for start in range(0, len(lines), size):
            for voice, group in itertools.groupby(lines[start : start + size], key=voice_for):
                groups.append((voice, list(group)))
        return groups

    def _make_clips(self, groups, clips: queue.Queue, stopped: threading.Event) -> None:
        """Make the speech, in its own thread. None marks the end."""
        try:
            for voice, lines in groups:
                text = " ".join(line.text for line in lines)
                with self._engine_in_use:
                    if stopped.is_set():
                        return
                    clip = self._make_clip(text, lines, voice)
                clips.put(clip)
        finally:
            clips.put(None)

    def _make_clip(self, text: str, lines: List[QuestTextLine], voice: str) -> Clip:
        self._busy_since = time.monotonic()
        try:
            audio = self.tts.generate(text, voice)
        except (Exception, SystemExit) as error:
            return Clip(text, lines, error=explain(error))
        finally:
            self._busy_since = None
        if is_silent(audio):
            return Clip(text, lines, error="the voice engine made no sound")
        return Clip(text, lines, audio)

    def _engine_hangs(self) -> bool:
        """Also true when the engine still hangs on a clip of an earlier speech."""
        since = self._busy_since
        return since is not None and time.monotonic() - since > LONGEST_WAIT

    def _play_clips(self, clips: queue.Queue, stopped: threading.Event) -> None:
        """Play the clips until the last one, a stop, or too many errors."""
        failures = 0
        while not stopped.is_set():
            try:
                # Polling wait to keep loop responsive
                clip = clips.get(timeout=0.2)
            except queue.Empty:
                if self._engine_hangs():
                    log.error(
                        f"The voice engine has been busy with one sentence for more than {LONGEST_WAIT} seconds. "
                        "The rest of this text is skipped. Start Khazad again if this keeps happening."
                    )
                    return
                continue

            if clip is None or stopped.is_set():
                return

            error = clip.error or self._play(clip, stopped)
            if not error:
                failures = 0
                continue
            failures += 1
            log.error(f"Not spoken: {clip.text!r}. Reason: {error}")
            if failures == MOST_FAILURES:
                log.error(f"Speech failed {MOST_FAILURES} times in a row, so the rest of this text is skipped.")
                return

    def _play(self, clip: Clip, stopped: threading.Event) -> str:
        """Play one clip. Returns why that failed, or an empty text."""
        voice_label = "NPC" if any(line.is_quoted for line in clip.lines) else "Narrator"
        log.info(f"Speaking [{voice_label}]: {clip.text}")
        _cfg = ConfigManager()
        volume = (
            _cfg.get_float("TTSSettings", "omnivoice_volume", fallback=0.5)
            if self.backend_id == "omnivoice"
            else _cfg.get_float("TTSSettings", "default_volume", fallback=0.4)
        )
        try:
            play_audio(clip.audio, self.tts.samplerate, volume=volume, stop_event=stopped)
        except Exception as error:
            return explain(error)
        time.sleep(0.1)
        return ""
