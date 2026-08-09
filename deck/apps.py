"""Installed-application lookup, backed by GTK's app/icon databases.

Only used by the configurator GUI -- the daemon never imports this, so it
has no GTK dependency at runtime.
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
