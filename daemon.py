#!/usr/bin/env python3
"""Long-running process: shows the clock, drives the key icons/launches, and
exposes a system tray icon with a Shut down action.

Run this in the background (e.g. on login, or auto-started by configurator.py).
Edit key assignments with configurator.py while this keeps running -- it
picks up changes automatically.
"""

import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

# The .deb package vendors this pure-Python library since Ubuntu's
# python3-elgato-streamdeck is too old to support the Neo; when running from
# a venv (development) this directory just won't exist and is a no-op.
_VENDOR_DIR = Path(__file__).parent / "vendor"
if _VENDOR_DIR.is_dir():
    sys.path.insert(0, str(_VENDOR_DIR))

import gi

gi.require_version("XApp", "1.0")
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, XApp

from deck import config as cfg
from deck.controller import StreamDeckController

ICON_PATH = Path(__file__).parent / "assets" / "tray-icon.png"
CONFIGURATOR_SCRIPT = Path(__file__).parent / "configurator.py"


def open_configurator():
    if cfg.is_configurator_running():
        return
    log = open(cfg.CONFIG_DIR / "configurator.log", "a")
    subprocess.Popen(
        [sys.executable, str(CONFIGURATOR_SCRIPT)],
        start_new_session=True,
        stdout=log,
        stderr=log,
    )


def main():
    controller = StreamDeckController()
    loop = GLib.MainLoop()
    device_thread = threading.Thread(target=controller.run, daemon=True)

    def shutdown(*_args):
        controller.stop()
        device_thread.join(timeout=3)
        loop.quit()
        return GLib.SOURCE_REMOVE

    icon = XApp.StatusIcon()
    icon.set_name("Stream Deck Neo")
    icon.set_icon_name(str(ICON_PATH))
    icon.set_tooltip_text("Stream Deck Neo")

    # Only two args are documented for XAppStatusIcon::activate across
    # versions, and their order isn't reliably introspectable here, so
    # double-click is measured with our own clock rather than trusting them.
    double_click_s = Gtk.Settings.get_default().get_property("gtk-double-click-time") / 1000
    last_click_time = 0.0

    def on_activate(*_args):
        nonlocal last_click_time
        now = time.monotonic()
        if now - last_click_time <= double_click_s:
            open_configurator()
            last_click_time = 0.0
        else:
            last_click_time = now

    icon.connect("activate", on_activate)

    menu = Gtk.Menu()
    quit_item = Gtk.MenuItem(label="Shut down")
    quit_item.connect("activate", shutdown)
    menu.append(quit_item)
    menu.show_all()
    icon.set_secondary_menu(menu)

    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, shutdown)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, shutdown)

    cfg.write_daemon_pid()
    device_thread.start()
    try:
        loop.run()
    finally:
        cfg.clear_daemon_pid()


if __name__ == "__main__":
    main()
