"""The read key and the stop key."""

from typing import Callable

from pynput import keyboard, mouse


def on_stop_key(callback: Callable[[], None]) -> keyboard.Listener:
    """Call ``callback`` each time F12 is released. Returns the running listener."""

    def on_release(key):
        if key == keyboard.Key.f12:
            callback()

    listener = keyboard.Listener(on_release=on_release)
    listener.start()
    return listener


def on_read_key(callback: Callable[[], None]) -> mouse.Listener:
    """Call ``callback`` each time the middle mouse button is pressed. Returns the running listener."""

    def on_click(_x, _y, button, pressed):
        if pressed and button == mouse.Button.middle:
            callback()

    listener = mouse.Listener(on_click=on_click)
    listener.start()
    return listener
