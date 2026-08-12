"""Load/save the key-assignment config shared between the daemon and the configurator GUI."""

import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "streamdeck-neo"
CONFIG_FILE = CONFIG_DIR / "config.json"
ICON_DIR = CONFIG_DIR / "icons"
DAEMON_PID_FILE = CONFIG_DIR / "daemon.pid"
CONFIGURATOR_PID_FILE = CONFIG_DIR / "configurator.pid"

AUTOSTART_DIR = Path.home() / ".config" / "autostart"
AUTOSTART_FILE = AUTOSTART_DIR / "streamdeck-neo-daemon.desktop"


def load_config():
    # Some of the _ensure_* migrations below write icons directly into
    # ICON_DIR without creating it themselves, relying on an earlier
    # migration having done so -- guarantee it exists regardless of order.
    ICON_DIR.mkdir(parents=True, exist_ok=True)

    if not CONFIG_FILE.exists():
        config = {"pages": {"home": {"keys": {}}}}
    else:
        with open(CONFIG_FILE) as f:
            config = json.load(f)
        if "pages" not in config:
            # Migrate the old single-page format: {"keys": {...}}.
            config = {"pages": {"home": {"keys": config.get("keys", {})}}}

    changed = _ensure_media_page(config)
    changed = _ensure_app_button(config, "3", "spotify.desktop", "Spotify", "media-spotify.png") or changed
    changed = _ensure_app_button(config, "7", "org.gnome.Rhythmbox3.desktop", "Rhythmbox", "media-rhythmbox.png") or changed
    changed = _ensure_meet_page(config) or changed
    changed = _ensure_meet_toggle_icons(config) or changed
    changed = _ensure_meet_extra_buttons(config) or changed
    if changed:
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


def _ensure_meet_page(config):
    """Adds the built-in Google Meet page the first time it's missing."""
    pages = config.setdefault("pages", {})
    if "meet" in pages:
        return False

    from deck import meet_icons

    icons = meet_icons.generate_all(ICON_DIR)
    pages["meet"] = {"keys": {
        "0": {
            "type": "meet", "action": "toggle_mic", "name": "Mic",
            "icon": icons["toggle_mic"], "icon_off": icons["toggle_mic_off"],
        },
        "1": {
            "type": "meet", "action": "toggle_camera", "name": "Camera",
            "icon": icons["toggle_camera"], "icon_off": icons["toggle_camera_off"],
        },
        "2": {"type": "meet", "action": "raise_hand", "name": "Raise Hand", "icon": icons["raise_hand"]},
        "3": {"type": "meet", "action": "hang_up", "name": "Hang Up", "icon": icons["hang_up"]},
        "4": {"type": "meet", "action": "toggle_captions", "name": "Captions", "icon": icons["toggle_captions"]},
        "5": {"type": "meet", "action": "toggle_chat", "name": "Chat", "icon": icons["toggle_chat"]},
        "6": {"type": "meet", "action": "toggle_participants", "name": "People", "icon": icons["toggle_participants"]},
        "7": {
            "type": "meet", "action": "toggle_picture_in_picture", "name": "PiP",
            "icon": icons["toggle_picture_in_picture"],
        },
    }}
    return True


def _ensure_meet_extra_buttons(config):
    """Adds keys for installs whose Meet page was created before they
    existed. Never touches an already-occupied key."""
    meet_keys = config.get("pages", {}).get("meet", {}).get("keys", {})
    additions = {
        "3": ("hang_up", "Hang Up"),
        "4": ("toggle_captions", "Captions"),
        "5": ("toggle_chat", "Chat"),
        "6": ("toggle_participants", "People"),
        "7": ("toggle_picture_in_picture", "PiP"),
    }
    missing = {k: v for k, v in additions.items() if k not in meet_keys}
    if not missing:
        return False

    from deck import meet_icons

    icons = meet_icons.generate_all(ICON_DIR)
    for key, (action, name) in missing.items():
        meet_keys[key] = {"type": "meet", "action": action, "name": name, "icon": icons[action]}
    return True


def _ensure_meet_toggle_icons(config):
    """Backfills icon_off on the Mic/Camera keys for installs whose Meet page
    was created before the off-state icon existed."""
    meet_keys = config.get("pages", {}).get("meet", {}).get("keys", {})
    missing = [
        entry for entry in meet_keys.values()
        if entry.get("type") == "meet" and entry.get("action") in ("toggle_mic", "toggle_camera")
        and "icon_off" not in entry
    ]
    if not missing:
        return False

    from deck import meet_icons

    icons = meet_icons.generate_all(ICON_DIR)
    for entry in missing:
        entry["icon_off"] = icons[f"{entry['action']}_off"]
    return True


def _ensure_app_button(config, key, app_id, label, icon_filename):
    """Adds an installed app's launcher to the given Media page key, the
    first time that key is empty and the app is installed. Never touches an
    already-occupied key."""
    media_keys = config.get("pages", {}).get("media", {}).get("keys", {})
    if key in media_keys:
        return False

    from deck import apps as app_index

    app = next((a for a in app_index.list_apps() if a["id"] == app_id), None)
    if app is None:
        return False

    icon_rel = f"icons/{icon_filename}"
    if not app_index.render_icon(app["icon"], ICON_DIR / icon_filename, size=96):
        return False

    media_keys[key] = {"type": "app", "name": label, "argv": app["argv"], "icon": icon_rel}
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


def is_autostart_enabled():
    return AUTOSTART_FILE.exists()


def set_autostart(enabled, exec_cmd):
    """exec_cmd is a fully-shell-quoted command string, e.g. from shlex.join()."""
    if enabled:
        AUTOSTART_DIR.mkdir(parents=True, exist_ok=True)
        AUTOSTART_FILE.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Stream Deck Neo Daemon\n"
            f"Exec={exec_cmd}\n"
            "NoDisplay=true\n"
            "X-GNOME-Autostart-enabled=true\n"
        )
    else:
        AUTOSTART_FILE.unlink(missing_ok=True)
