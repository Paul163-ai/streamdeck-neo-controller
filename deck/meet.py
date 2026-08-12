"""Google Meet controls, implemented by finding the Meet browser window,
activating it, then sending Meet's own keyboard shortcuts -- Meet is a web
app, not a system app, so there's no MPRIS/D-Bus hook like the media page
uses; this is the only way to drive it from outside the tab.

Shortcuts per Google's own documentation (support.google.com/a/users/answer/
9896256, support.google.com/meet/answer/9298571): Ctrl+D toggles the mic,
Ctrl+E toggles the camera, Ctrl+Alt+H raises/lowers your hand, C toggles
captions, Ctrl+Alt+C toggles chat, Ctrl+Alt+P toggles the participants
panel. "Show Meet" doesn't send a shortcut at all -- it just activates the
Meet window, useful for bringing the call back to front from any page.

Meet deliberately has no keyboard shortcut for leaving/hanging up a call (to
prevent accidental hangups), so "hang up" here is Ctrl+W -- it closes the
Meet browser tab, which is the closest available equivalent, not a real
in-app action.

There's no screen-share action: Ctrl+Alt+T ("start presenting") collides
with Cinnamon's own default "Open Terminal" shortcut, which is grabbed
globally at the desktop level and intercepts the keystroke before it ever
reaches the browser -- so it can't be sent reliably without changing that
system shortcut.

Window matching is a plain title substring match ("Meet"), since Meet runs
as a browser tab with no separate window class to key off of -- it'll only
find a Meet tab if the browser exposes _NET_WM_NAME for it (true for
Chrome/Chromium/Brave/Firefox) and there happens to be a tab titled that.
"""

from Xlib import X, XK
from Xlib.display import Display
from Xlib.ext import xtest
from Xlib.protocol import event as xevent

WINDOW_TITLE_MATCH = "Meet"

_display = None


def _get_display():
    global _display
    if _display is None:
        _display = Display()
    return _display


def _find_window(display, substr):
    root = display.screen().root
    net_client_list = display.intern_atom("_NET_CLIENT_LIST")
    net_wm_name = display.intern_atom("_NET_WM_NAME")
    utf8_string = display.intern_atom("UTF8_STRING")

    prop = root.get_full_property(net_client_list, X.AnyPropertyType)
    if not prop:
        return None

    substr = substr.lower()
    for win_id in prop.value:
        win = display.create_resource_object("window", win_id)
        name_prop = win.get_full_property(net_wm_name, utf8_string)
        if not name_prop:
            continue
        title = name_prop.value.decode("utf-8", "replace")
        if substr in title.lower():
            return win_id
    return None


def _activate_window(display, win_id):
    root = display.screen().root
    win = display.create_resource_object("window", win_id)
    net_active_window = display.intern_atom("_NET_ACTIVE_WINDOW")
    ev = xevent.ClientMessage(
        window=win,
        client_type=net_active_window,
        data=(32, [1, X.CurrentTime, 0, 0, 0]),
    )
    mask = X.SubstructureRedirectMask | X.SubstructureNotifyMask
    root.send_event(ev, event_mask=mask)
    display.flush()


def _send_shortcut(keysym, ctrl=True, alt=False, shift=False):
    display = _get_display()
    win_id = _find_window(display, WINDOW_TITLE_MATCH)
    if win_id is None:
        return
    _activate_window(display, win_id)
    display.sync()

    ctrl_kc = display.keysym_to_keycode(XK.XK_Control_L)
    alt_kc = display.keysym_to_keycode(XK.XK_Alt_L)
    shift_kc = display.keysym_to_keycode(XK.XK_Shift_L)
    key = display.keysym_to_keycode(keysym)

    if ctrl:
        xtest.fake_input(display, X.KeyPress, ctrl_kc)
    if alt:
        xtest.fake_input(display, X.KeyPress, alt_kc)
    if shift:
        xtest.fake_input(display, X.KeyPress, shift_kc)
    xtest.fake_input(display, X.KeyPress, key)
    display.sync()
    xtest.fake_input(display, X.KeyRelease, key)
    if shift:
        xtest.fake_input(display, X.KeyRelease, shift_kc)
    if alt:
        xtest.fake_input(display, X.KeyRelease, alt_kc)
    if ctrl:
        xtest.fake_input(display, X.KeyRelease, ctrl_kc)
    display.sync()


def toggle_mic():
    _send_shortcut(XK.XK_d)


def toggle_camera():
    _send_shortcut(XK.XK_e)


def raise_hand():
    _send_shortcut(XK.XK_h, alt=True)


def toggle_captions():
    _send_shortcut(XK.XK_c, ctrl=False)


def hang_up():
    _send_shortcut(XK.XK_w)


def toggle_chat():
    _send_shortcut(XK.XK_c, alt=True)


def toggle_participants():
    _send_shortcut(XK.XK_p, alt=True)


def show_meet():
    """Just brings the Meet window to the front -- no shortcut sent."""
    display = _get_display()
    win_id = _find_window(display, WINDOW_TITLE_MATCH)
    if win_id is not None:
        _activate_window(display, win_id)


ACTIONS = {
    "toggle_mic": toggle_mic,
    "toggle_camera": toggle_camera,
    "raise_hand": raise_hand,
    "toggle_captions": toggle_captions,
    "hang_up": hang_up,
    "toggle_chat": toggle_chat,
    "toggle_participants": toggle_participants,
    "show_meet": show_meet,
}


def run_action(name):
    action = ACTIONS.get(name)
    if action:
        action()
