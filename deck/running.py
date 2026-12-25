"""Finds out which apps have windows open, and closes them, by asking Cinnamon
over D-Bus.

Cinnamon already works out which window belongs to which .desktop file (it
needs to for its own panel), so this reuses that rather than guessing from
process names. It also works the same on X11 and Wayland.

On any other desktop the call fails and running_ids() returns None: the dots
simply don't appear, and long press does nothing special.
"""

import json

from gi.repository import Gio, GLib

TIMEOUT_MS = 1500

# Each app is known by its .desktop id. When Cinnamon can't tie a window to a
# .desktop file (common with AppImages) it invents an id like "window:83", so
# those are known by window class instead, as "wm:audacity".
_KEYS_JS = (
    "function keys(a) {"
    " let id = a.get_id().replace(/:flatpak$/, '');"
    " if (!id.startsWith('window:')) return [id];"
    " return a.get_windows().map(w => w.get_wm_class()).filter(c => c)"
    ".map(c => 'wm:' + c.toLowerCase()); }"
    " let apps = imports.gi.Cinnamon.AppSystem.get_default().get_running()"
    ".filter(a => a.get_windows().length > 0);"
)

_LIST_JS = (
    "(function() { " + _KEYS_JS +
    " return apps.reduce((all, a) => all.concat(keys(a)), []); })()"
)

# request_quit() closes windows the same way their own X button does, so an
# app with unsaved work still gets to ask about it.
_QUIT_JS = (
    "(function(ids) { " + _KEYS_JS +
    " apps = apps.filter(a => keys(a).some(k => ids.includes(k)));"
    " apps.forEach(a => a.request_quit());"
    " return apps.length; })(%s)"
)


def _eval(script):
    """Run script inside Cinnamon; returns the decoded result, or None on failure."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        reply = bus.call_sync(
            "org.Cinnamon", "/org/Cinnamon", "org.Cinnamon", "Eval",
            GLib.Variant("(s)", (script,)), GLib.VariantType("(bs)"),
            Gio.DBusCallFlags.NO_AUTO_START, TIMEOUT_MS, None,
        )
        ok, result = reply.unpack()
        return json.loads(result) if ok and result else None
    except (GLib.Error, ValueError):
        return None


def running_ids():
    """Set of .desktop ids (or "wm:" names) with an open window, or None if unknown."""
    ids = _eval(_LIST_JS)
    return set(ids) if isinstance(ids, list) else None


def request_quit(app_ids):
    """Ask every running app in app_ids to close. True if any was running."""
    return bool(_eval(_QUIT_JS % json.dumps(sorted(app_ids))))
