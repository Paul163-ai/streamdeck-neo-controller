"""Executes media-control actions by synthesizing the real XF86Audio* hardware
key events over X11 (via XTest) -- the same events a physical keyboard sends.

This means the desktop's own media-key handling does the work, which gets us
the on-screen volume/mute OSD for free and routes play/pause/next/previous
through whatever player the desktop considers active, instead of us
reimplementing (and second-guessing) that logic ourselves.
"""

from Xlib import X
from Xlib.display import Display
import Xlib.keysymdef.xf86 as xf86

KEYSYMS = {
    "play_pause": xf86.XK_XF86_AudioPlay,
    "next": xf86.XK_XF86_AudioNext,
    "previous": xf86.XK_XF86_AudioPrev,
    "volume_up": xf86.XK_XF86_AudioRaiseVolume,
    "volume_down": xf86.XK_XF86_AudioLowerVolume,
    "mute": xf86.XK_XF86_AudioMute,
}

_display = None


def _get_display():
    global _display
    if _display is None:
        _display = Display()
    return _display


def _send_key(keysym):
    from Xlib.ext import xtest

    display = _get_display()
    keycode = display.keysym_to_keycode(keysym)
    if not keycode:
        return
    xtest.fake_input(display, X.KeyPress, keycode)
    display.sync()
    xtest.fake_input(display, X.KeyRelease, keycode)
    display.sync()


def run_action(name):
    keysym = KEYSYMS.get(name)
    if keysym:
        _send_key(keysym)
