# Stream Deck Neo Controller

An unofficial Linux controller for the [Elgato Stream Deck Neo](https://www.elgato.com/en/stream-deck-neo), built because Elgato doesn't ship Linux software. Written for Linux Mint (Cinnamon) but should work on any GTK-based desktop.

It turns the Neo's lower info panel into a live clock, lets you assign installed applications to its 8 keys through a GUI, and adds Media and Google Meet control pages reachable via the two touch keys — using the desktop's own OSD and Meet's own keyboard shortcuts rather than reimplementing either.

![Configurator window showing the Home page's 8 assigned keys](assets/screenshot-configurator.png)

## Features

- **Live clock** on the lower info panel (`h:mm AM/PM` + date), updates only when the displayed text actually changes.
- **8 assignable keys** on the Home page — launch any installed application, with its real icon pulled from your GTK icon theme.
- **Running-app dot and long press to close** -- a green dot marks any assigned app with a window open. Tap a key to launch its app; hold it for about a second to close it (the same as clicking its X, so apps can still ask about unsaved work). Works on X11 and Wayland, but needs Cinnamon.
- **GUI configurator** (`configurator.py`):
  - Search picker over every installed app (via `Gio.AppInfo`, so it respects `.desktop` files properly — no hand-rolled parsing).
  - Drag-and-drop to reorder keys.
  - Right-click a key to rename its label.
  - "Start on login" checkbox.
- **Two touch keys beside the screen handle all page navigation**, so no page ever has to sacrifice one of its 8 keys for a "switch page" button: the left one (glows purple) cycles through Home → Media → Meet → Home...; the right one (glows orange) always jumps straight back Home.
- **Media page**:
  - Previous / Play-Pause / Next / **Spotify** (top row)
  - Vol− / Mute / Vol+ / **Rhythmbox** (bottom row, Spotify/Rhythmbox auto-added only if installed)
  - Volume, mute, and playback actions are sent as real `XF86Audio*` key events over X11 (via XTest), so Cinnamon's own on-screen volume/mute overlay appears and playback commands route through the desktop's own "active player" logic — this app doesn't decide which player to control or draw its own OSD.
- **Google Meet page** — Mic / Camera / Raise Hand / Hang Up (top row), Captions / Chat / People / Show Meet (bottom row). Meet is a web app with no MPRIS/D-Bus hook, so these work by finding the browser window whose title contains "Meet" and activating it; most of them then also send Meet's own keyboard shortcuts (Ctrl+D, Ctrl+E, Ctrl+Alt+H, C, Ctrl+Alt+C, Ctrl+Alt+P) — **Show Meet** just does the activation, bringing the call to the front from any page without touching call state.
  - The Mic/Camera icons show a red off-slash when muted/off. There's no way to actually read Meet's state (no page access, just blind keystrokes), so this is only a *locally tracked assumption* that flips every press — it can drift out of sync if you also click Meet's own on-screen buttons, or a call starts pre-muted.
  - **Hang Up** sends Ctrl+W (closes the Meet browser tab) — Meet deliberately has no in-app "leave call" shortcut, to prevent accidental hangups, so this is the closest available equivalent, not a real in-app action.
  - No screen-share button: Meet's own shortcut for it (Ctrl+Alt+T) collides with Cinnamon's default "Open Terminal" shortcut, which is grabbed globally at the desktop level and intercepts the keystroke before it reaches the browser.
- **Background daemon** (`daemon.py`) — owns the USB connection exclusively, survives the GUI closing, and exposes a system tray icon (`XApp.StatusIcon`):
  - Double-click → opens the configurator (won't spawn a duplicate if one's already open).
  - Right-click → **Shut down**.
- Config and rendered icons live in `~/.config/streamdeck-neo/` — the daemon watches `config.json` for changes and re-renders live, no restart needed after editing assignments.

## How it's put together

```
daemon.py           Owns the physical device. Renders the clock, renders key
                     icons, dispatches key presses, runs the tray icon.
configurator.py      Tkinter GUI. Only ever edits config.json + writes icon
                     PNGs -- never opens the USB device itself, so it can't
                     conflict with the daemon.
deck/
  config.py          Load/save config.json, pidfiles, autostart entry.
                      Also seeds the built-in Media and Meet pages (and the
                      Spotify/Rhythmbox buttons, if installed) the first
                      time they're missing -- never touches a key you've
                      already set.
  controller.py       The device loop: clock rendering, key image rendering,
                      page cycling (PAGE_ORDER), action dispatch.
  apps.py             Installed-app lookup + icon rendering via GTK
                      (Gio.AppInfo / Gtk.IconTheme). Only imported by the
                      GUI, by config.py's one-time page seeding, and by the
                      controller to match keys to running apps.
  running.py           Asks Cinnamon over D-Bus which apps have windows open,
                      and asks them to close.
  media.py             Media actions, implemented as synthetic XF86Audio*
                      key events (python-xlib/XTest) rather than calling
                      pactl or MPRIS directly.
  media_icons.py       Draws the six media-control glyph icons with Pillow.
  meet.py              Google Meet actions: finds the Meet browser window by
                      title, activates it via an EWMH _NET_ACTIVE_WINDOW
                      message, then (for most actions) sends one of Meet's
                      own keyboard shortcuts.
  meet_icons.py         Draws the Meet page's glyph icons with Pillow.
assets/
  icon.png / generate_icon.py   The app's own icon (a little 8-key grid).
packaging/
  build-deb.sh          Builds the .deb described below.
```

Both `daemon.py` and `configurator.py` write a pidfile under `~/.config/streamdeck-neo/` on startup and check it before launching a second copy of themselves — so opening the configurator auto-starts the daemon if it isn't running, and double-clicking the tray icon won't ever open two configurator windows.

## Installing

### Option A — the `.deb` package

```bash
sudo apt install ./packaging/streamdeck-neo-controller_1.2.0_all.deb
```

This installs to `/opt/streamdeck-neo-controller`, adds `streamdeck-neo-daemon` / `streamdeck-neo-configurator` to your `PATH`, registers the app in your applications menu, and installs a udev rule so the Neo works without root. Everything it depends on (`python3-pil`, `python3-gi`, `gir1.2-gtk-3.0`, `gir1.2-xapp-1.0`, `python3-tk`, `python3-xlib`, `libhidapi-hidraw0`, `pulseaudio-utils`) is a stock Ubuntu/Mint package — the only thing vendored inside the `.deb` itself is the pure-Python `StreamDeck` library, since Ubuntu's `python3-elgato-streamdeck` package predates Neo support.

To rebuild the package after making changes:

```bash
bash packaging/build-deb.sh
```

### Option B — run from source

```bash
python3 -m venv venv
./venv/bin/pip install streamdeck pillow python-xlib
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-xapp-1.0 python3-tk pulseaudio-utils
./venv/bin/python daemon.py &
./venv/bin/python configurator.py
```

You'll also need a udev rule granting your user access to the device (the `.deb` installs one automatically; for source installs, `python3-elgato-streamdeck` or `streamdeck-ui` from the Ubuntu repos will also pull one in as a side effect if you have either installed):

```
SUBSYSTEM=="usb", ATTRS{idVendor}=="0fd9", ATTRS{idProduct}=="009a", TAG+="uaccess"
```

## Usage

- **Assign a key**: open the configurator, click a key, search for an app, click **Assign**.
- **Reorder keys**: drag one key onto another to swap them.
- **Rename a key's label**: right-click it → **Rename...**
- **Clear a key**: click it → **Clear key**.
- **Autostart**: check **Start on login** in the configurator.
- **Switch pages**: press the left touch key (glows purple) to cycle Home → Media → Meet; press the right one (glows orange) to jump straight back Home from anywhere.
- **Quit everything**: right-click the tray icon → **Shut down**.

## Requirements

- Elgato Stream Deck Neo (USB ID `0fd9:009a`). The device layout (8 keys, 2 touch keys, 248×58 info screen) is Neo-specific; other Stream Deck models aren't supported by this app.
- A GTK-based Linux desktop with a running D-Bus session (for `Gio.AppInfo`, the tray icon, and media-key OSD integration).
- X11 (the media-key synthesis uses XTest, which Wayland sessions don't expose the same way).
