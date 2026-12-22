"""Makes speech for each sentence and plays it, while later sentences are being made."""

import queue
import threading
import time

from khazad.reading.quest_text import QuestText, QuestTextLine, tag_quoted_lines
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger
from khazad.speech.playback import play_audio, stop_audio
from khazad.voices.selection import VoiceSelection

log = setup_logger("SPEECH")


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
        self._suppress_until = (
            0.0  # cooldown timestamp to prevent auto-retrigger after stop
        )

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

        # 4. Suppress auto-retrigger for 2 seconds (prevents watcher from
        #    immediately re-firing after F12 wipe)
        self._suppress_until = time.time() + 2.0

        log.info("Audio queue wiped and playback stopped.")

    def speak(self, quest_text: QuestText, voice_selection: VoiceSelection) -> None:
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
        """
        # Guard: if stop was recently requested, suppress this auto-trigger
        if time.time() < self._suppress_until:
            log.info("Suppressed auto-trigger (recent F12 stop)")
            return

        # Reset stop event for new playback
        self.stop_event.clear()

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

        def producer():
            clean_lines = [line for line in quest_text.lines if line.text.strip()]

            if self.backend_id == "omnivoice":
                _cfg = ConfigManager()
                chunk_size = _cfg.get_int(
                    "TTSSettings", "omnivoice_chunk_size", fallback=2
                )
                for i in range(0, len(clean_lines), chunk_size):
                    if self.stop_event.is_set():
                        return
                    batch = clean_lines[i : i + chunk_size]
                    # Group consecutive lines that share the same voice
                    j = 0
                    while j < len(batch):
                        voice = _voice_for_line(batch[j])
                        group = [batch[j]]
                        k = j + 1
                        while k < len(batch) and _voice_for_line(batch[k]) == voice:
                            group.append(batch[k])
                            k += 1
                        full_text = " ".join(line.text for line in group)
                        if full_text:
                            audio = self.tts.generate(full_text, voice)
                            if self.stop_event.is_set():
                                return
                            self.audio_queue.put(
                                (full_text, audio, self.tts.samplerate, group)
                            )
                        j = k
            else:
                for line in clean_lines:
                    if self.stop_event.is_set():
                        return
                    voice = _voice_for_line(line)
                    audio = self.tts.generate(line.text, voice)
                    if self.stop_event.is_set():
                        return
                    self.audio_queue.put(
                        (line.text, audio, self.tts.samplerate, [line])
                    )

            self.audio_queue.put(None)

        threading.Thread(target=producer, daemon=True).start()

        log.info(
            f"Playback started: NPC={voice_selection.npc_name} | Voice={voice_selection.category}"
        )
        while not self.stop_event.is_set():
            try:
                # Polling wait to keep loop responsive
                item = self.audio_queue.get(timeout=0.2)
            except queue.Empty:
                continue

            if item is None:
                break

            text, audio, sr, lines = item

            if self.stop_event.is_set():
                break

            voice_label = "NPC" if any(ln.is_quoted for ln in lines) else "Narrator"
            log.info(f"Speaking [{voice_label}]: {text}")

            if len(audio) > 0:
                _cfg = ConfigManager()
                vol = (
                    _cfg.get_float("TTSSettings", "omnivoice_volume", fallback=0.5)
                    if self.backend_id == "omnivoice"
                    else _cfg.get_float("TTSSettings", "default_volume", fallback=0.4)
                )
                play_audio(audio, sr, volume=vol, stop_event=self.stop_event)

                time.sleep(0.1)

        log.info("Playback ended")
