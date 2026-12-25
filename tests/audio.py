"""Replace hardware audio only in tests, before application modules import it."""

import sys
import types


def install():
    """Install a no-op sounddevice module without initializing PortAudio."""
    sounddevice = types.ModuleType("sounddevice")
    setattr(sounddevice, "play", lambda *args, **kwargs: None)
    setattr(sounddevice, "stop", lambda *args, **kwargs: None)
    sys.modules["sounddevice"] = sounddevice
