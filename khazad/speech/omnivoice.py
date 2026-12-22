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
from khazad.speech.base import TTSBackend
from khazad.voices.cloned_voices import ClonedVoices
from khazad.voices.library import load_voice_library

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
        self.tts = OmniVoice.from_pretrained(
            "k2-fsa/OmniVoice",
            device_map=device,
            dtype=torch.float16,
        )
        self.samplerate = 24000
        ref_audio_dir = Path(_cfg.get_str("Paths", "ref_audio_dir"))
        self._tts_speed = _cfg.get_float("TTSSettings", "tts_speed", fallback=1.1)
        self._tts_wave_steps = _cfg.get_int(
            "TTSSettings", "tts_wave_steps", fallback=16
        )
        self.voice_library = load_voice_library(ref_audio_dir)

        total_voices = sum(len(v) for v in self.voice_library.values())
        log.info(f"OmniVoice ready. Loaded {total_voices} reference voices.")

        self._warmup()

    def _warmup(self):
        """
        Runs a short, silent generation to compile PyTorch CUDA graphs.
        """
        log.info("Warming up OmniVoice (takes ~10s for first run)...")
        try:
            if "narrator" in self.voice_library:
                voice_id = "narrator|0"
            elif self.voice_library:
                first_cat = list(self.voice_library.keys())[0]
                voice_id = f"{first_cat}|0"
            else:
                log.warning("No voices found for warmup.")
                return

            t0 = time.time()
            self.generate("Warmup.", voice_id, warmup=True)
            t1 = time.time()
            log.info(f"Warmup complete in {t1 - t0:.2f}s.")
        except Exception as e:
            log.warning(f"Warmup failed (non-critical): {e}")

    def generate(self, text: str, voice_id: str, warmup: bool = False) -> np.ndarray:
        if "|" not in voice_id:
            return np.array([], dtype=np.float32)

        category, idx_str = voice_id.split("|")
        try:
            idx = int(idx_str)
            ref_data = self.voice_library[category][idx]
        except (ValueError, IndexError, KeyError):
            log.error(f"Invalid voice_id: {voice_id}")
            return np.array([], dtype=np.float32)

        if not warmup:
            log.info(f"Cloning [{category}] (source: {Path(ref_data['audio']).name})")

        try:
            result = self.tts.generate(
                text=text,
                ref_audio=ref_data["audio"],
                ref_text=ref_data["text"],
                num_step=self._tts_wave_steps,
                speed=self._tts_speed,
            )
            audio = result[0]
            if isinstance(audio, torch.Tensor):
                wav = audio.detach().cpu().numpy().squeeze()
            else:
                wav = np.asarray(audio).squeeze()
            return wav.astype(np.float32)
        except Exception as e:
            log.error(f"Generation failed: {e}")
            return np.array([], dtype=np.float32)
