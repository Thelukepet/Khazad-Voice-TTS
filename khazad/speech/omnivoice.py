"""OmniVoice: speech on the GPU that imitates a recorded voice."""

# > Standard Library
import time
from pathlib import Path

# > Third-party Libraries
import numpy as np
import torch
from omnivoice import OmniVoice

# > Local Dependencies
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger
from khazad.speech.base import TTSBackend, is_silent
from khazad.voices.cloned_voices import ClonedVoices
from khazad.voices.library import load_all_voices

log = setup_logger("OMNIVOICE")


class OmniVoiceBackend(ClonedVoices, TTSBackend):
    """
    High-quality Voice Cloning Backend using OmniVoice (GPU only).
    """

    def __init__(self):
        """
        Initializes the OmniVoice model on the GPU and loads the voice library.
        """
        _cfg = ConfigManager()
        device = _cfg.device
        log.info(f"Loading OmniVoice Model on {device}...")

        self.backend_id = "omnivoice"
        if device == "cpu":
            self.notice = (
                "OmniVoice runs without a graphics card now, which is very slow. "
                "If you have an NVIDIA card, run the installer again and choose your CUDA version. "
                "Otherwise choose CPU (Kokoro) at the start."
            )
        self.tts = OmniVoice.from_pretrained(
            "k2-fsa/OmniVoice",
            device_map=device,
            dtype=torch.float16,
        )
        self.samplerate = 24000
        self._tts_speed = _cfg.get_float("TTSSettings", "tts_speed", fallback=1.1)
        self._tts_wave_steps = _cfg.get_int(
            "TTSSettings", "tts_wave_steps", fallback=16
        )
        self.voice_library = load_all_voices()

        total_voices = sum(len(v) for v in self.voice_library.values())
        log.info(f"OmniVoice ready. Loaded {total_voices} reference voices.")

        self._warmup()

    def _warmup(self):
        """
        Runs a short, silent generation to compile PyTorch CUDA graphs.

        Raises the error when speech cannot be made, so that Kokoro takes over. One recording can be damaged,
        so a second one is tried.
        """
        log.info("Warming up OmniVoice (takes ~10s for first run)...")
        filled = [category for category, voices in self.voice_library.items() if voices]
        categories = sorted(filled, key=lambda category: category != "narrator")[:2]
        if not categories:
            raise RuntimeError("there are no voice recordings. Run the installer again to repair it")

        failure = None
        for category in categories:
            t0 = time.time()
            try:
                if is_silent(self.generate("Warmup.", f"{category}|0")):
                    raise RuntimeError("OmniVoice made no sound")
            except Exception as error:
                log.warning(f"Warmup with a voice of {category} failed: {error}")
                failure = failure or error
            else:
                log.info(f"Warmup complete in {time.time() - t0:.2f}s.")
                return
        raise failure

    def generate(self, text: str, voice_id: str) -> np.ndarray:
        """
        Generates audio that imitates the recording ``category|number``.
        """
        category, _, number = voice_id.partition("|")
        try:
            ref_data = self.voice_library[category][int(number)]
        except (ValueError, IndexError, KeyError):
            raise ValueError(f"there is no voice {voice_id}") from None

        log.info(f"Cloning [{category}] (source: {Path(ref_data['audio']).name})")
        result = self.tts.generate(
            text=text,
            ref_audio=ref_data["audio"],
            ref_text=ref_data["text"],
            num_step=self._tts_wave_steps,
            speed=self._tts_speed,
        )
        audio = result[0]
        if isinstance(audio, torch.Tensor):
            audio = audio.detach().cpu().numpy()
        return np.asarray(audio).squeeze().astype(np.float32)
