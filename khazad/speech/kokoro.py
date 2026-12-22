"""Kokoro: fast speech on the CPU."""

# > Third-party Libraries
import numpy as np
from kokoro import KPipeline

# > Local Dependencies
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger
from khazad.speech.base import TTSBackend
from khazad.voices.kokoro_voices import KokoroVoices

log = setup_logger("KOKORO")


class KokoroBackend(KokoroVoices, TTSBackend):
    """
    Standard CPU-based TTS Backend using the Kokoro model.
    Good for users without powerful NVIDIA GPUs.

    Attributes
    ----------
    pipeline : KPipeline
        The loaded Kokoro inference pipeline.
    samplerate : int
        Audio sample rate (24000 Hz).
    backend_id : str
        Identifier for the backend ('kokoro').
    """

    def __init__(self):
        """
        Initializes the Kokoro pipeline on the CPU.
        """
        log.info("Loading Kokoro Voice Model...")
        try:
            self.backend_id = "kokoro"  # Explicit ID for memory separation
            self.pipeline = KPipeline(lang_code="a", device="cpu")
            _cfg = ConfigManager()
            self.samplerate = _cfg.get_int("TTSSettings", "sample_rate", fallback=24000)
            self._tts_speed = _cfg.get_float("TTSSettings", "tts_speed", fallback=1.1)
            log.info("Voice model ready (CPU mode).")
        except Exception as e:
            log.error(f"Failed to initialize Kokoro: {e}")
            raise

    def generate(self, text: str, voice_id: str) -> np.ndarray:
        """
        Generates audio using Kokoro.
        """
        generator = self.pipeline(
            text, voice=voice_id, speed=self._tts_speed, split_pattern=r"\n+"
        )

        chunks = [audio for _, _, audio in generator if audio is not None]

        if chunks:
            return np.concatenate(chunks).astype(np.float32)

        return np.array([], dtype=np.float32)
