"""The size of the screen, and how large the game interface is compared with the shipped templates."""

from typing import Optional, Tuple

from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("SCREEN")

# Filled by the first call to get_screen_resolution
_cached_resolution: Optional[Tuple[int, int]] = None
_cached_scale_factor: Optional[float] = None


def base_resolution() -> Tuple[int, int]:
    """The screen size at which the shipped templates were made."""
    cfg = ConfigManager()
    return (
        cfg.get_int("Detection", "base_resolution_x", fallback=2560),
        cfg.get_int("Detection", "base_resolution_y", fallback=1440),
    )


def get_screen_resolution() -> Tuple[int, int]:
    """
    Returns the actual screen resolution in pixels,
    accounting for Windows DPI scaling.

    Uses ctypes to call GetDeviceCaps for the physical resolution,
    falling back to PIL/ImageGrab if ctypes is unavailable.
    """
    global _cached_resolution
    if _cached_resolution is not None:
        return _cached_resolution

    try:
        import ctypes.wintypes

        hdc = ctypes.windll.user32.GetDC(0)
        # LOGPIXELSX = 88, LOGPIXELSY = 90 — DPI in each axis
        HORZRES = ctypes.windll.gdi32.GetDeviceCaps(hdc, 8)  # Desktop width
        VERTRES = ctypes.windll.gdi32.GetDeviceCaps(hdc, 10)  # Desktop height
        LOGPIXELSX = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)
        ctypes.windll.user32.ReleaseDC(0, hdc)

        if LOGPIXELSX > 0 and HORZRES > 0:
            # Scale virtual pixels by DPI ratio to get physical pixels
            _cached_resolution = (
                int(HORZRES * LOGPIXELSX / 96),
                int(VERTRES * LOGPIXELSX / 96),
            )
            log.info(
                f"🖥️ Physical resolution: {_cached_resolution[0]}x{_cached_resolution[1]} "
                f"(DPI scale: {LOGPIXELSX / 96:.2f}x)"
            )
            return _cached_resolution
    except Exception:
        pass

    # Fallback: use PIL screen size
    try:
        from PIL import ImageGrab

        img = ImageGrab.grab()
        _cached_resolution = (img.size[0], img.size[1])
        log.info(
            f"🖥️ Resolution (PIL fallback): {_cached_resolution[0]}x{_cached_resolution[1]}"
        )
        return _cached_resolution
    except Exception:
        pass

    # Last resort: assume base resolution
    _cached_resolution = base_resolution()
    log.warning(
        f"⚠️ Could not detect resolution, assuming {base_resolution()[0]}x{base_resolution()[1]}"
    )
    return _cached_resolution


def get_scale_factor() -> float:
    """
    Returns the scale factor relative to the base resolution (2560x1440).

    LOTRO's UI scales linearly with resolution, so we use width ratio:
        1080p -> 1920/2560 = 0.75
        1440p -> 2560/2560 = 1.0
        4K     -> 3840/2560 = 1.5
    """
    global _cached_scale_factor
    if _cached_scale_factor is not None:
        return _cached_scale_factor

    res = get_screen_resolution()
    _cached_scale_factor = res[0] / base_resolution()[0]
    log.info(
        f"📏 Scale factor: {_cached_scale_factor:.3f}x (base: {base_resolution()[0]}x{base_resolution()[1]})"
    )
    return _cached_scale_factor
