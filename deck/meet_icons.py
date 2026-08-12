"""Generates simple flat glyph icons for the Google Meet page's keys."""

from PIL import Image, ImageDraw

SIZE = 96
BG = (32, 32, 36, 255)
FG = (235, 235, 240, 255)


def _canvas():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, SIZE - 4, SIZE - 4], radius=16, fill=BG)
    return img, draw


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


GENERATORS = {
    "toggle_mic": icon_mic,
    "toggle_camera": icon_camera,
    "raise_hand": icon_hand,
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
