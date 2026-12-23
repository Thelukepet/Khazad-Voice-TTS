"""Kokoro: fast speech on the CPU."""

# > Standard Library
import sys

# > Third-party Libraries
import numpy as np
import spacy
import torch
from kokoro import KPipeline

# > Local Dependencies
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger
from khazad.speech.base import TTSBackend
from khazad.voices.kokoro_voices import KokoroVoices

log = setup_logger("KOKORO")

LANGUAGE_MODEL = "en_core_web_sm"
LANGUAGE_MODEL_FILE = (
    "https://github.com/explosion/spacy-models/releases/download/"
    "en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl"
)

if not hasattr(torch.jit, "script"):
    # Torch 2.16 no longer has it, and a package that Kokoro uses still needs it. It only made code faster.
    torch.jit.script = lambda function, *args, **kwargs: function


def _start_pipeline() -> KPipeline:
    try:
        return KPipeline(lang_code="a", device="cpu")
    except (Exception, SystemExit) as error:
        # Kokoro lets spaCy download its language model. When that fails, spaCy raises an error or closes the program
        if spacy.util.is_package(LANGUAGE_MODEL):
            raise
        raise RuntimeError(
            "the English language model for Kokoro is missing and could not be downloaded.\n"
            "To repair it, check your internet connection, run these two commands in a command window, "
            "and start Khazad again:\n"
            f'  "{sys.executable}" -m ensurepip\n'
            f'  "{sys.executable}" -m pip install {LANGUAGE_MODEL_FILE}'
        ) from error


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
        self.backend_id = "kokoro"  # Explicit ID for memory separation
        self.pipeline = _start_pipeline()
        _cfg = ConfigManager()
        self.samplerate = _cfg.get_int("TTSSettings", "sample_rate", fallback=24000)
        self._tts_speed = _cfg.get_float("TTSSettings", "tts_speed", fallback=1.1)
        log.info("Voice model ready (CPU mode).")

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
