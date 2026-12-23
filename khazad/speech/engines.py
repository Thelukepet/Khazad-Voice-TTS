"""Starts the voice engine the user chose: Kokoro (CPU) or OmniVoice (GPU)."""

from khazad.settings.logs import setup_logger
from khazad.speech.base import TTSBackend, explain

log = setup_logger("SPEECH")


def get_tts_backend(device_choice: str = "cpu") -> TTSBackend:
    """
    Start a voice engine. Kokoro takes over when OmniVoice cannot start; its ``notice`` says so.

    Parameters
    ----------
    device_choice : str
        'cpu' for KokoroBackend, 'gpu' for OmniVoiceBackend.
    """
    if device_choice != "gpu":
        log.info("User selected CPU (Kokoro). Initializing...")
        return _start_kokoro()

    log.info("User selected GPU (OmniVoice). Initializing...")
    try:
        from khazad.speech.omnivoice import OmniVoiceBackend

        return OmniVoiceBackend()
    except (Exception, SystemExit) as error:
        reason = explain(error)
    log.error(f"Failed to load OmniVoice (GPU): {reason}")
    log.warning("Falling back to Kokoro (CPU) automatically.")
    engine = _start_kokoro()
    engine.notice = f"OmniVoice (GPU) could not start, so Kokoro (CPU) speaks. Reason: {reason}"
    return engine


def _start_kokoro() -> TTSBackend:
    from khazad.speech.kokoro import KokoroBackend

    return KokoroBackend()
