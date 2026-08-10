#!/usr/bin/env python3
"""Generates the app's icons: a little stream-deck-like glyph (key grid +
screen strip), in a full-color variant (app menu / window icon) and a
black-and-white variant (system tray icon)."""

from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 128
ASSETS = Path(__file__).parent

COLOR_BODY = (30, 30, 34, 255)
COLOR_KEYS = [
    (247, 148, 30), (0, 174, 239), (141, 198, 63), (236, 0, 140),
    (255, 222, 23), (102, 45, 145), (0, 166, 81), (237, 28, 36),
]
COLOR_SCREEN = (60, 60, 66, 255)

MONO_BODY = (0, 0, 0, 255)
MONO_KEYS = [(255, 255, 255, 255)] * 8
MONO_SCREEN = (255, 255, 255, 255)


def draw_icon(body, key_colors, screen):
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    margin = 8
    draw.rounded_rectangle([margin, margin, SIZE - margin, SIZE - margin], radius=18, fill=body)

    cols, rows = 4, 2
    grid_pad = 20
    key_gap = 6
    top_pad = 18
    bottom_pad = 30

    grid_w = SIZE - 2 * grid_pad
    grid_h = SIZE - top_pad - bottom_pad
    key_w = (grid_w - (cols - 1) * key_gap) / cols
    key_h = (grid_h - (rows - 1) * key_gap) / rows

    for row in range(rows):
        for col in range(cols):
            x0 = grid_pad + col * (key_w + key_gap)
            y0 = top_pad + row * (key_h + key_gap)
            x1 = x0 + key_w
            y1 = y0 + key_h
            draw.rounded_rectangle([x0, y0, x1, y1], radius=4, fill=key_colors[row * cols + col])

    screen_y0 = SIZE - bottom_pad + 4
    screen_y1 = SIZE - margin - 6
    draw.rounded_rectangle([grid_pad, screen_y0, SIZE - grid_pad, screen_y1], radius=4, fill=screen)

    return img


draw_icon(COLOR_BODY, COLOR_KEYS, COLOR_SCREEN).save(ASSETS / "icon.png")
print(f"wrote {ASSETS / 'icon.png'}")

draw_icon(MONO_BODY, MONO_KEYS, MONO_SCREEN).save(ASSETS / "tray-icon.png")
print(f"wrote {ASSETS / 'tray-icon.png'}")
