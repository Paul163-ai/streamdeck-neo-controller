"""Generates simple flat glyph icons for the Google Meet page's keys."""

from PIL import Image, ImageDraw, ImageFont

SIZE = 96
BG = (32, 32, 36, 255)
FG = (235, 235, 240, 255)
OFF_RED = (237, 28, 36, 255)
HANG_UP_RED = (217, 42, 42, 255)
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _canvas():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, SIZE - 4, SIZE - 4], radius=16, fill=BG)
    return img, draw


def _with_off_slash(img):
    """Overlays a red diagonal off-slash (bottom-left to top-right), the
    same convention Meet's own muted mic/camera icons use. Drawn with a dark
    halo first so the red reads clearly against the light glyph underneath."""
    img = img.copy()
    draw = ImageDraw.Draw(img)
    draw.line([(16, SIZE - 16), (SIZE - 16, 16)], fill=BG, width=11)
    draw.line([(16, SIZE - 16), (SIZE - 16, 16)], fill=OFF_RED, width=7)
    return img


def icon_mic():
    img, draw = _canvas()
    cx = SIZE / 2
    draw.rounded_rectangle([cx - 12, 22, cx + 12, 58], radius=12, fill=FG)
    draw.arc([cx - 22, 34, cx + 22, 70], start=0, end=180, fill=FG, width=5)
    draw.line([(cx, 68), (cx, 78)], fill=FG, width=5)
    draw.line([(cx - 14, 78), (cx + 14, 78)], fill=FG, width=5)
    return img


def icon_camera():
    img, draw = _canvas()
    cy = SIZE / 2
    draw.rounded_rectangle([20, cy - 16, 62, cy + 16], radius=6, fill=FG)
    draw.polygon([(62, cy - 10), (78, cy - 18), (78, cy + 18), (62, cy + 10)], fill=FG)
    return img


def icon_hand():
    img, draw = _canvas()
    cx = SIZE / 2
    base_y = 74
    draw.rounded_rectangle([cx - 16, 40, cx + 16, base_y], radius=10, fill=FG)
    finger_w = 7
    for i, h in enumerate([26, 22, 24, 20]):
        x0 = cx - 16 + i * finger_w + 2
        draw.rounded_rectangle([x0, 40 - h + 10, x0 + finger_w - 2, 46], radius=3, fill=FG)
    return img


def icon_captions():
    img, draw = _canvas()
    draw.rounded_rectangle([14, 30, SIZE - 14, SIZE - 30], radius=8, outline=FG, width=5)
    font = ImageFont.truetype(FONT_PATH, 24)
    draw.text((SIZE / 2, SIZE / 2), "CC", font=font, fill=FG, anchor="mm")
    return img


def icon_chat():
    img, draw = _canvas()
    draw.rounded_rectangle([16, 20, SIZE - 16, 66], radius=14, fill=FG)
    draw.polygon([(30, 62), (30, 80), (48, 62)], fill=FG)
    for dx in (-16, 0, 16):
        cx = SIZE / 2 + dx
        draw.ellipse([cx - 4, 39, cx + 4, 47], fill=BG)
    return img


def _person(draw, cx, cy, scale=1.0):
    r = 11 * scale
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=FG)
    body_w = 30 * scale
    body_top = cy + r * 0.7
    draw.pieslice([cx - body_w / 2, body_top, cx + body_w / 2, body_top + body_w], start=180, end=360, fill=FG)


def icon_participants():
    img, draw = _canvas()
    back = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    _person(ImageDraw.Draw(back), SIZE / 2 - 14, 38, scale=0.8)
    img.alpha_composite(back)
    front = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    _person(ImageDraw.Draw(front), SIZE / 2 + 12, 46, scale=1.0)
    img.alpha_composite(front)
    return img


def icon_show_meet():
    """A window coming to the front -- used for the "just show the Meet
    window" action, which doesn't send any Meet shortcut."""
    img, draw = _canvas()
    draw.rounded_rectangle([14, 14, SIZE - 32, SIZE - 40], radius=5, outline=FG, width=4)
    draw.rounded_rectangle([30, 32, SIZE - 14, SIZE - 14], radius=5, fill=FG)
    return img


def icon_hang_up():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, SIZE - 4, SIZE - 4], radius=16, fill=HANG_UP_RED)

    handset = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    hd = ImageDraw.Draw(handset)
    cy = SIZE / 2
    hd.rounded_rectangle([24, cy - 7, 72, cy + 7], radius=7, fill=FG)
    hd.ellipse([14, cy - 13, 38, cy + 13], fill=FG)
    hd.ellipse([58, cy - 13, 82, cy + 13], fill=FG)
    handset = handset.rotate(135, resample=Image.BICUBIC, center=(SIZE / 2, SIZE / 2))
    img.alpha_composite(handset)
    return img


GENERATORS = {
    "toggle_mic": icon_mic,
    "toggle_mic_off": lambda: _with_off_slash(icon_mic()),
    "toggle_camera": icon_camera,
    "toggle_camera_off": lambda: _with_off_slash(icon_camera()),
    "raise_hand": icon_hand,
    "toggle_captions": icon_captions,
    "hang_up": icon_hang_up,
    "toggle_chat": icon_chat,
    "toggle_participants": icon_participants,
    "show_meet": icon_show_meet,
}


def generate_all(icon_dir):
    """Renders every Meet glyph into icon_dir, returns {action: relative_path}."""
    icon_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, generator in GENERATORS.items():
        rel_path = f"icons/meet-{name}.png"
        generator().save(icon_dir.parent / rel_path)
        paths[name] = rel_path
    return paths
