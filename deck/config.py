"""Load/save the key-assignment config shared between the daemon and the configurator GUI."""

import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "streamdeck-neo"
CONFIG_FILE = CONFIG_DIR / "config.json"
ICON_DIR = CONFIG_DIR / "icons"
DAEMON_PID_FILE = CONFIG_DIR / "daemon.pid"
CONFIGURATOR_PID_FILE = CONFIG_DIR / "configurator.pid"


def load_config():
    if not CONFIG_FILE.exists():
        config = {"pages": {"home": {"keys": {}}}}
    else:
        with open(CONFIG_FILE) as f:
            config = json.load(f)
        if "pages" not in config:
            # Migrate the old single-page format: {"keys": {...}}.
            config = {"pages": {"home": {"keys": config.get("keys", {})}}}

    if _ensure_media_page(config):
        save_config(config)

    return config


def _ensure_media_page(config):
    """Adds the built-in Media page (reached via the Neo's touch keys) the
    first time it's missing. Never touches the Home page's assignments."""
    pages = config.setdefault("pages", {})
    if "media" in pages:
        return False

    from deck import media_icons

    icons = media_icons.generate_all(ICON_DIR)
    pages["media"] = {"keys": {
        "0": {"type": "media", "action": "previous", "name": "Previous", "icon": icons["previous"]},
        "1": {"type": "media", "action": "play_pause", "name": "Play/Pause", "icon": icons["play_pause"]},
        "2": {"type": "media", "action": "next", "name": "Next", "icon": icons["next"]},
        "4": {"type": "media", "action": "volume_down", "name": "Vol -", "icon": icons["volume_down"]},
        "5": {"type": "media", "action": "mute", "name": "Mute", "icon": icons["mute"]},
        "6": {"type": "media", "action": "volume_up", "name": "Vol +", "icon": icons["volume_up"]},
    }}
    return True


def save_config(config):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_suffix(".tmp")
    with open(tmp, "w") as f:
        json.dump(config, f, indent=2)
    tmp.replace(CONFIG_FILE)


def _write_pid(pid_file):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    pid_file.write_text(str(os.getpid()))


def _is_running(pid_file, marker):
    """True if pid_file names a live process whose cmdline still contains marker."""
    try:
        pid = int(pid_file.read_text().strip())
    except (FileNotFoundError, ValueError):
        return False
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            cmdline = f.read()
    except FileNotFoundError:
        return False
    return marker.encode() in cmdline


def write_daemon_pid():
    _write_pid(DAEMON_PID_FILE)


def clear_daemon_pid():
    DAEMON_PID_FILE.unlink(missing_ok=True)


def is_daemon_running():
    return _is_running(DAEMON_PID_FILE, "daemon.py")


def write_configurator_pid():
    _write_pid(CONFIGURATOR_PID_FILE)


def clear_configurator_pid():
    CONFIGURATOR_PID_FILE.unlink(missing_ok=True)


def is_configurator_running():
    return _is_running(CONFIGURATOR_PID_FILE, "configurator.py")
