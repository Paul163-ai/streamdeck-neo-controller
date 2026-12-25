#!/usr/bin/env python3
"""GUI to assign installed apps to the Stream Deck Neo's 8 keys.

This never opens the USB device -- it only edits config.json and writes
rendered icon PNGs. daemon.py (if running) picks up changes automatically.
"""

import shlex
import subprocess
import sys
from pathlib import Path

import tkinter as tk
from tkinter import simpledialog, ttk

from PIL import Image, ImageTk

from deck import apps as app_index
from deck import config as cfg

KEY_COLS = 4
KEY_ROWS = 2
THUMB_SIZE = 64
APP_ICON = Path(__file__).parent / "assets" / "icon.png"
DAEMON_SCRIPT = Path(__file__).parent / "daemon.py"
DRAG_THRESHOLD = 6
HOVER_COLOR = "#4a90d9"
AUTOSTART_EXEC = shlex.join([sys.executable, str(DAEMON_SCRIPT)])


def ensure_daemon_running():
    """Launch daemon.py detached if it isn't already running, so the clock and
    keys work as soon as the configurator is opened -- e.g. from the app menu."""
    if cfg.is_daemon_running():
        return
    cfg.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    log = open(cfg.CONFIG_DIR / "daemon.log", "a")
    subprocess.Popen(
        [sys.executable, str(DAEMON_SCRIPT)],
        start_new_session=True,
        stdout=log,
        stderr=log,
    )


class AssignDialog(tk.Toplevel):
    def __init__(self, parent, all_apps, on_assign, on_clear):
        super().__init__(parent)
        self.title("Assign an app")
        self.geometry("360x420")
        self.all_apps = all_apps
        self.on_assign = on_assign
        self.on_clear = on_clear
        self.selected = None
        self._thumb = None

        search_var = tk.StringVar()
        search = ttk.Entry(self, textvariable=search_var)
        search.pack(fill="x", padx=8, pady=8)
        search.focus_set()

        self.listbox = tk.Listbox(self)
        self.listbox.pack(fill="both", expand=True, padx=8)

        preview_row = ttk.Frame(self)
        preview_row.pack(fill="x", padx=8, pady=8)
        self.preview_label = ttk.Label(preview_row)
        self.preview_label.pack(side="left")
        self.name_label = ttk.Label(preview_row, text="")
        self.name_label.pack(side="left", padx=8)

        button_row = ttk.Frame(self)
        button_row.pack(fill="x", padx=8, pady=8)
        ttk.Button(button_row, text="Assign", command=self._assign).pack(side="left")
        ttk.Button(button_row, text="Clear key", command=self._clear).pack(side="left", padx=8)
        ttk.Button(button_row, text="Cancel", command=self.destroy).pack(side="right")

        self.filtered = list(self.all_apps)
        self._refresh_list()

        search_var.trace_add("write", lambda *_: self._filter(search_var.get()))
        self.listbox.bind("<<ListboxSelect>>", self._on_select)
        self.listbox.bind("<Double-Button-1>", lambda e: self._assign())

    def _refresh_list(self):
        self.listbox.delete(0, "end")
        for a in self.filtered:
            self.listbox.insert("end", a["name"])

    def _filter(self, text):
        text = text.lower()
        self.filtered = [a for a in self.all_apps if text in a["name"].lower()]
        self._refresh_list()

    def _on_select(self, _event):
        sel = self.listbox.curselection()
        if not sel:
            return
        self.selected = self.filtered[sel[0]]
        self.name_label.config(text=self.selected["name"])
        preview_path = cfg.CONFIG_DIR / "preview.png"
        if app_index.render_icon(self.selected["icon"], preview_path, size=48):
            img = Image.open(preview_path)
            self._thumb = ImageTk.PhotoImage(img)
            self.preview_label.config(image=self._thumb)
        else:
            self.preview_label.config(image="")

    def _assign(self):
        if self.selected:
            self.on_assign(self.selected)
        self.destroy()

    def _clear(self):
        self.on_clear()
        self.destroy()


class ConfiguratorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Stream Deck Neo Configurator")
        self.resizable(False, False)

        if APP_ICON.exists():
            self._app_icon = ImageTk.PhotoImage(Image.open(APP_ICON))
            self.iconphoto(True, self._app_icon)

        self.config_data = cfg.load_config()
        self.config_data.setdefault("pages", {}).setdefault("home", {}).setdefault("keys", {})

        self.all_apps = app_index.list_apps()
        self.key_buttons = {}
        self.key_thumbs = {}
        self.key_default_bg = {}

        self._drag_key = None
        self._drag_start = None
        self._dragging = False
        self._hover_key = None

        grid = ttk.Frame(self, padding=12)
        grid.pack()

        for key in range(KEY_COLS * KEY_ROWS):
            row, col = divmod(key, KEY_COLS)
            # Fixed-size holder: Tk's Button width/height switch from character
            # units to pixel units once an image is set, which would otherwise
            # shrink and distort the button as soon as an icon is assigned.
            holder = tk.Frame(grid, width=100, height=110)
            holder.grid(row=row, column=col, padx=6, pady=6)
            holder.grid_propagate(False)

            btn = tk.Button(holder, compound="top")
            btn.pack(fill="both", expand=True)
            self.key_buttons[key] = btn
            self.key_default_bg[key] = btn.cget("background")

            btn.bind("<ButtonPress-1>", lambda e, k=key: self._on_press(k, e))
            btn.bind("<B1-Motion>", self._on_motion)
            btn.bind("<ButtonRelease-1>", self._on_release)
            btn.bind("<Button-3>", lambda e, k=key: self._on_right_click(k, e))

            self._refresh_key_button(key)

        self.autostart_var = tk.BooleanVar(value=cfg.is_autostart_enabled())
        autostart_check = ttk.Checkbutton(
            self, text="Start on login", variable=self.autostart_var,
            command=self._on_autostart_toggle,
        )
        autostart_check.pack(pady=(0, 10))

    def _on_autostart_toggle(self):
        cfg.set_autostart(self.autostart_var.get(), AUTOSTART_EXEC)

    def _home_keys(self):
        return self.config_data["pages"]["home"]["keys"]

    def _refresh_key_button(self, key):
        entry = self._home_keys().get(str(key))
        btn = self.key_buttons[key]
        if not entry:
            btn.config(text="Empty", image="")
            self.key_thumbs[key] = None
            return

        icon_path = cfg.CONFIG_DIR / entry["icon"]
        if icon_path.exists():
            icon = Image.open(icon_path).convert("RGBA")
            icon.thumbnail((THUMB_SIZE, THUMB_SIZE), Image.LANCZOS)
            # Paste onto a fixed square canvas so non-square source icons
            # (and their differing aspect ratios) don't distort the layout.
            square = Image.new("RGBA", (THUMB_SIZE, THUMB_SIZE), (0, 0, 0, 0))
            pos = ((THUMB_SIZE - icon.width) // 2, (THUMB_SIZE - icon.height) // 2)
            square.paste(icon, pos, icon)
            thumb = ImageTk.PhotoImage(square)
            self.key_thumbs[key] = thumb
            btn.config(image=thumb, text=entry.get("name", ""))
        else:
            btn.config(text=entry.get("name", ""), image="")

    def _open_dialog(self, key):
        def on_assign(app):
            icon_rel = f"icons/{key}.png"
            app_index.render_icon(app["icon"], cfg.CONFIG_DIR / icon_rel, size=96)
            self._home_keys()[str(key)] = {
                "type": "app",
                "name": app["name"],
                "app_id": app["id"],
                "argv": app["argv"],
                "icon": icon_rel,
            }
            cfg.save_config(self.config_data)
            self._refresh_key_button(key)

        def on_clear():
            self._home_keys().pop(str(key), None)
            cfg.save_config(self.config_data)
            self._refresh_key_button(key)

        AssignDialog(self, self.all_apps, on_assign, on_clear)

    def _on_right_click(self, key, event):
        if str(key) not in self._home_keys():
            return
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Rename...", command=lambda: self._rename_key(key))
        menu.tk_popup(event.x_root, event.y_root)

    def _rename_key(self, key):
        entry = self._home_keys().get(str(key))
        if not entry:
            return
        new_name = simpledialog.askstring(
            "Rename", "Key label:", initialvalue=entry.get("name", ""), parent=self,
        )
        if not new_name:
            return
        entry["name"] = new_name
        cfg.save_config(self.config_data)
        self._refresh_key_button(key)

    def _key_at(self, x_root, y_root):
        widget = self.winfo_containing(x_root, y_root)
        for key, btn in self.key_buttons.items():
            if widget is btn:
                return key
        return None

    def _set_hover(self, key):
        if key == self._hover_key:
            return
        if self._hover_key is not None and self._hover_key != self._drag_key:
            self.key_buttons[self._hover_key].config(bg=self.key_default_bg[self._hover_key])
        if key is not None and key != self._drag_key:
            self.key_buttons[key].config(bg=HOVER_COLOR)
        self._hover_key = key

    def _on_press(self, key, event):
        self._drag_key = key
        self._drag_start = (event.x_root, event.y_root)
        self._dragging = False

    def _on_motion(self, event):
        if self._drag_key is None:
            return
        if not self._dragging:
            dx = event.x_root - self._drag_start[0]
            dy = event.y_root - self._drag_start[1]
            if abs(dx) < DRAG_THRESHOLD and abs(dy) < DRAG_THRESHOLD:
                return
            self._dragging = True
            self.key_buttons[self._drag_key].config(relief="sunken")
            self.config(cursor="fleur")

        self._set_hover(self._key_at(event.x_root, event.y_root))

    def _on_release(self, event):
        key = self._drag_key
        dragging = self._dragging
        # Resolve the drop target from the release event's own position rather
        # than trusting the last motion sample -- motion events can be
        # coalesced/lag behind, so the final hover reading is sometimes stale
        # by the time the button actually comes up.
        target = self._key_at(event.x_root, event.y_root)

        self._set_hover(None)
        self._drag_key = None
        self._dragging = False
        self.config(cursor="")

        if key is None:
            return
        self.key_buttons[key].config(relief="raised")

        if dragging:
            if target is not None and target != key:
                self._swap_keys(key, target)
        else:
            self._open_dialog(key)

    def _swap_keys(self, key_a, key_b):
        keys = self._home_keys()
        entry_a = keys.pop(str(key_a), None)
        entry_b = keys.pop(str(key_b), None)
        if entry_b is not None:
            keys[str(key_a)] = entry_b
        if entry_a is not None:
            keys[str(key_b)] = entry_a
        cfg.save_config(self.config_data)
        self._refresh_key_button(key_a)
        self._refresh_key_button(key_b)


if __name__ == "__main__":
    cfg.ICON_DIR.mkdir(parents=True, exist_ok=True)
    ensure_daemon_running()
    cfg.write_configurator_pid()
    try:
        ConfiguratorApp().mainloop()
    finally:
        cfg.clear_configurator_pid()
