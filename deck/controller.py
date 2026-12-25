"""Owns the Stream Deck Neo device: renders the clock, renders key icons from
config, and launches the configured app when a key is pressed.

This is the only thing allowed to talk to the USB device -- the configurator
GUI only ever edits config.json, never opens the deck itself.
"""

import subprocess
import sys
import threading
import time
from datetime import datetime

from PIL import Image, ImageDraw, ImageFont
from StreamDeck.DeviceManager import DeviceManager
from StreamDeck.ImageHelpers import PILHelper

from . import apps as app_index
from . import config as cfg
from . import media
from . import meet
from . import running

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
TIME_FORMAT = "%-I:%M %p"
DATE_FORMAT = "%a %d %b"
BRIGHTNESS = 60
ICON_MAX_SIZE = 70
LABEL_MAX_CHARS = 10

# Holding an app key this long closes the app instead of launching it.
LONG_PRESS_S = 0.8
# The "running" dot: bottom right of the icon, clear of the label below it.
DOT_CENTRE = (86, 66)
DOT_RADIUS = 6
DOT_COLOR = (60, 210, 90)

# The two touch keys beside the screen aren't part of any page -- they're
# permanent navigation, since they exist outside the 8-key grid (nothing to
# lose reassigning them). Left cycles through the built-in pages in order;
# right always jumps straight back Home. This scales to any number of pages
# without needing to spend a slot on any single page's own 8 keys.
PAGE_ORDER = ["home", "media", "meet"]
NEXT_TOUCH_COLOR = (90, 60, 200)
HOME_TOUCH_COLOR = (230, 120, 40)

# How long to wait before retrying after the device drops out -- e.g. the
# kernel re-enumerates it as a new USB instance on suspend/resume, which
# invalidates whatever handle was already open.
RECONNECT_DELAY = 3

# Meet actions whose icon should reflect on/off state. There's no way to
# read Meet's actual mic/camera state (no page access, just blind
# keystrokes), so this is only a locally-tracked assumption that flips on
# every press -- it can drift out of sync if you also click Meet's own
# on-screen buttons, or a call starts pre-muted.
MEET_TOGGLE_ACTIONS = {"toggle_mic", "toggle_camera"}


class StreamDeckController:
    def __init__(self):
        self.deck = None
        self.lock = threading.Lock()
        self.running = False
        self.time_font = ImageFont.truetype(FONT_PATH, 28)
        self.date_font = ImageFont.truetype(FONT_PATH, 12)
        self.label_font = ImageFont.truetype(FONT_PATH, 13)
        self.config = {"pages": {"home": {"keys": {}}}}
        self.config_mtime = None
        self.last_clock_text = None
        self.active_page = "home"
        self.next_touch_key = None
        self.home_touch_key = None
        # action -> bool, True meaning "on" (unmuted / camera on). Assumed
        # state only -- see MEET_TOGGLE_ACTIONS.
        self.meet_toggle_state = {}
        # .desktop ids with open windows, as last reported by Cinnamon.
        self.running_ids = set()
        self._app_ids_cache = {}
        # key -> Timer, for app keys currently held down.
        self._held = {}
        self._held_lock = threading.Lock()

    def connect(self):
        decks = DeviceManager().enumerate()
        self.deck = next((d for d in decks if d.deck_type() == "Stream Deck Neo"), None)
        if self.deck is None:
            raise RuntimeError("No Stream Deck Neo found.")
        self.deck.open()
        self.deck.reset()
        self.deck.set_brightness(BRIGHTNESS)
        self.deck.set_key_callback(self._on_key)
        self.next_touch_key = self.deck.KEY_COUNT
        self.home_touch_key = self.deck.KEY_COUNT + 1
        self.deck.set_key_color(self.next_touch_key, *NEXT_TOUCH_COLOR)
        self.deck.set_key_color(self.home_touch_key, *HOME_TOUCH_COLOR)
        # Force a redraw even if the clock text hasn't changed since the
        # last (now-stale) render -- the physical screen is blank after the
        # reset() above, whether this is the first connect or a reconnect.
        self.last_clock_text = None

    def _current_keys(self):
        pages = self.config.get("pages", {})
        page = pages.get(self.active_page)
        if page is None:
            self.active_page = "home"
            page = pages.get("home", {"keys": {}})
        return page.get("keys", {})

    def _on_key(self, deck, key, state):
        if not state:
            self._on_key_up(key)
            return
        if key == self.next_touch_key:
            pages_present = [p for p in PAGE_ORDER if p in self.config.get("pages", {})]
            if self.active_page in pages_present:
                idx = pages_present.index(self.active_page)
                self.active_page = pages_present[(idx + 1) % len(pages_present)]
            else:
                self.active_page = "home"
            self._render_all_keys()
            return
        if key == self.home_touch_key:
            self.active_page = "home"
            self._render_all_keys()
            return
        entry = self._current_keys().get(str(key))
        if not entry:
            return
        if entry.get("type", "app") == "app":
            # Wait to see whether this is a tap (launch, on release) or a
            # long press (close). Media and Meet keys still act instantly.
            timer = threading.Timer(LONG_PRESS_S, self._on_long_press, (key, entry))
            timer.daemon = True
            timer.entry = entry
            with self._held_lock:
                self._held[key] = timer
            timer.start()
        else:
            self._run_action(key, entry)

    def _on_key_up(self, key):
        # Whoever removes the key from _held gets to act on it, so a release
        # right on the threshold can't both launch and close.
        with self._held_lock:
            timer = self._held.pop(key, None)
        if timer:
            timer.cancel()
            self._run_action(key, timer.entry)

    def _on_long_press(self, key, entry):
        with self._held_lock:
            if self._held.pop(key, None) is None:
                return
        # Nothing open to close: treat it as an ordinary press.
        if not running.request_quit(self._app_ids(entry)):
            self._run_action(key, entry)

    def _app_ids(self, entry):
        cache_key = (entry.get("app_id"), tuple(entry.get("argv") or ()))
        if cache_key not in self._app_ids_cache:
            self._app_ids_cache[cache_key] = app_index.desktop_ids_for(
                entry.get("argv"), entry.get("app_id"))
        return self._app_ids_cache[cache_key]

    def _is_running(self, entry):
        return entry.get("type", "app") == "app" and bool(self._app_ids(entry) & self.running_ids)

    def _update_running(self):
        """Redraw any key whose app has opened or closed since the last check."""
        now_running = running.running_ids() or set()
        if now_running == self.running_ids:
            return
        keys = self._current_keys()
        before = {k: self._is_running(e) for k, e in keys.items()}
        self.running_ids = now_running
        for k, entry in keys.items():
            if self._is_running(entry) != before[k]:
                self._render_key(int(k))

    def _run_action(self, key, entry):
        kind = entry.get("type", "app")
        if kind == "app":
            argv = entry.get("argv")
            if argv:
                try:
                    subprocess.Popen(argv, start_new_session=True)
                except (FileNotFoundError, OSError):
                    pass
        elif kind == "media":
            media.run_action(entry.get("action"))
        elif kind == "meet":
            action = entry.get("action")
            meet.run_action(action)
            if action in MEET_TOGGLE_ACTIONS:
                self.meet_toggle_state[action] = not self.meet_toggle_state.get(action, True)
                self._render_key(key)

    def _reload_config_if_changed(self):
        try:
            mtime = cfg.CONFIG_FILE.stat().st_mtime
        except FileNotFoundError:
            return
        if mtime != self.config_mtime:
            self.config_mtime = mtime
            self.config = cfg.load_config()
            self._app_ids_cache = {}
            self._render_all_keys()

    def _render_all_keys(self):
        for key in range(self.deck.KEY_COUNT):
            self._render_key(key)

    def _render_key(self, key):
        entry = self._current_keys().get(str(key))
        image = PILHelper.create_key_image(self.deck)
        draw = ImageDraw.Draw(image)

        if entry and entry.get("icon"):
            icon_rel = entry["icon"]
            action = entry.get("action")
            if action in MEET_TOGGLE_ACTIONS and not self.meet_toggle_state.get(action, True):
                icon_rel = entry.get("icon_off", icon_rel)
            icon_path = cfg.CONFIG_DIR / icon_rel
            if icon_path.exists():
                icon = Image.open(icon_path).convert("RGBA")
                icon.thumbnail((ICON_MAX_SIZE, ICON_MAX_SIZE), Image.LANCZOS)
                pos = ((image.width - icon.width) // 2, 4)
                image.paste(icon, pos, icon)

        if entry and entry.get("name"):
            label = entry["name"]
            if len(label) > LABEL_MAX_CHARS:
                label = label[:LABEL_MAX_CHARS - 1] + "…"
            bbox = draw.textbbox((0, 0), label, font=self.label_font)
            w = bbox[2] - bbox[0]
            draw.text(((image.width - w) / 2 - bbox[0], 78), label, font=self.label_font, fill="white")

        if entry and self._is_running(entry):
            x, y = DOT_CENTRE
            r = DOT_RADIUS
            # Black ring so it stands out against any icon colour.
            draw.ellipse((x - r - 2, y - r - 2, x + r + 2, y + r + 2), fill="black")
            draw.ellipse((x - r, y - r, x + r, y + r), fill=DOT_COLOR)

        with self.lock:
            self.deck.set_key_image(key, PILHelper.to_native_key_format(self.deck, image))

    def _render_clock(self):
        now = datetime.now()
        time_text = now.strftime(TIME_FORMAT)
        date_text = now.strftime(DATE_FORMAT)

        clock_text = time_text + date_text
        if clock_text == self.last_clock_text:
            return
        self.last_clock_text = clock_text

        image = PILHelper.create_screen_image(self.deck)
        draw = ImageDraw.Draw(image)
        w, h = image.size

        tb = draw.textbbox((0, 0), time_text, font=self.time_font)
        tw = tb[2] - tb[0]
        draw.text(((w - tw) / 2 - tb[0], 12 - tb[1]), time_text, font=self.time_font, fill="white")

        db = draw.textbbox((0, 0), date_text, font=self.date_font)
        dw = db[2] - db[0]
        draw.text(((w - dw) / 2 - db[0], h - 20), date_text, font=self.date_font, fill="grey")

        with self.lock:
            self.deck.set_screen_image(PILHelper.to_native_screen_format(self.deck, image))

    def run(self):
        self.running = True
        while self.running:
            try:
                self.connect()
                self._reload_config_if_changed()
                self._render_all_keys()
                self._device_loop()
            except Exception as exc:
                print(f"[streamdeck] device error, reconnecting: {exc}", file=sys.stderr)
                self._safe_disconnect()
                if self.running:
                    time.sleep(RECONNECT_DELAY)
        self._safe_disconnect()

    def _device_loop(self):
        while self.running:
            self._render_clock()
            self._reload_config_if_changed()
            self._update_running()
            time.sleep(1 - (time.time() % 1))

    def _safe_disconnect(self):
        # A key held when the device dropped out will never send its release.
        with self._held_lock:
            for timer in self._held.values():
                timer.cancel()
            self._held.clear()
        if self.deck is None:
            return
        try:
            with self.lock:
                self.deck.set_screen_image(None)
                for key in range(self.deck.KEY_COUNT):
                    self.deck.set_key_image(key, None)
                if self.next_touch_key is not None:
                    self.deck.set_key_color(self.next_touch_key, 0, 0, 0)
                    self.deck.set_key_color(self.home_touch_key, 0, 0, 0)
                self.deck.close()
        except Exception:
            pass
        self.deck = None

    def stop(self):
        self.running = False
