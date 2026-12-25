"""Installed-application lookup, backed by GTK's app/icon databases.

Used by the configurator GUI, by config.py's one-time page seeding, and by
the daemon to match keys to running apps.
"""

import re

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gtk

FIELD_CODE_RE = re.compile(r"%[fFuUdDnNickvm]")


def list_apps():
    """Return installed, user-visible apps as dicts with id/name/argv/icon (a Gio.Icon)."""
    apps = []
    for info in Gio.AppInfo.get_all():
        if not info.should_show():
            continue
        cmdline = info.get_commandline()
        if not cmdline:
            continue
        try:
            _, argv = GLib.shell_parse_argv(cmdline)
        except GLib.Error:
            continue
        argv = [a for a in argv if not FIELD_CODE_RE.fullmatch(a)]
        if not argv:
            continue
        apps.append({
            "id": info.get_id(),
            "name": info.get_name(),
            "argv": argv,
            "icon": info.get_icon(),
        })
    apps.sort(key=lambda a: a["name"].lower())
    return apps


def desktop_ids_for(argv, app_id=None):
    """All .desktop ids that launch argv. There can be several (Brave installs
    two, for instance) and the desktop may report a window under any of them.
    Falls back to matching just the program name, in case an upgrade changed
    the launcher's options, but only if that's unambiguous.

    Also includes "wm:" names, for windows the desktop couldn't match to a
    .desktop file -- see running.py."""
    ids = {app_id} if app_id else set()
    if not argv:
        return ids
    same_program = set()
    wm_classes = {}
    for info in Gio.AppInfo.get_all():
        try:
            _, other = GLib.shell_parse_argv(info.get_commandline() or "")
        except GLib.Error:
            continue
        other = [a for a in other if not FIELD_CODE_RE.fullmatch(a)]
        if not other or not info.get_id():
            continue
        get_class = getattr(info, "get_startup_wm_class", None)
        wm_classes[info.get_id()] = get_class() if get_class else None
        if other == argv:
            ids.add(info.get_id())
        elif other[0].rsplit("/", 1)[-1] == argv[0].rsplit("/", 1)[-1]:
            same_program.add(info.get_id())
    if not ids and len(same_program) == 1:
        ids = same_program

    names = {i.removesuffix(".desktop") for i in ids}
    names |= {wm_classes[i] for i in ids if wm_classes.get(i)}
    program = argv[0].rsplit("/", 1)[-1].lower()
    if program.endswith(".appimage"):
        names.add(program.removesuffix(".appimage"))
    return ids | {"wm:" + n.lower() for n in names}


def render_icon(gicon, dest_path, size=96):
    """Rasterize a Gio.Icon (PNG or SVG, any theme) to a PNG file at dest_path."""
    theme = Gtk.IconTheme.get_default()
    info = theme.lookup_by_gicon(gicon, size, 0) if gicon else None
    if info is None:
        info = theme.lookup_icon("application-x-executable", size, 0)
    if info is None:
        return False
    pixbuf = info.load_icon()
    pixbuf.savev(str(dest_path), "png", [], [])
    return True
