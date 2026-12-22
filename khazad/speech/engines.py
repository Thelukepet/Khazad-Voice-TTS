"""Starts the voice engine the user chose: Kokoro (CPU) or OmniVoice (GPU)."""

from khazad.settings.logs import setup_logger

log = setup_logger("SPEECH")


def get_tts_backend(device_choice: str = "cpu"):
    """
    Factory function to return the requested TTS backend.

    Parameters
    ----------
    device_choice : str
        'cpu' for KokoroBackend, 'gpu' for OmniVoiceBackend.

    Returns
    -------
    TTSBackend
        An instance of the selected backend.
    """
    if device_choice == "gpu":
        log.info("User selected GPU (OmniVoice). Initializing...")
        try:
            from khazad.speech.omnivoice import OmniVoiceBackend

            return OmniVoiceBackend()
        except Exception as e:
            log.error(f"Failed to load OmniVoice (GPU): {e}")
            log.warning("Falling back to Kokoro (CPU) automatically.")
            from khazad.speech.kokoro import KokoroBackend

            return KokoroBackend()
    else:
        log.info("User selected CPU (Kokoro). Initializing...")
        from khazad.speech.kokoro import KokoroBackend

        return KokoroBackend()
