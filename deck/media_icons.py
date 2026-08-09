"""Generates simple flat glyph icons for the media-control page's keys."""

from PIL import Image, ImageDraw

SIZE = 96
BG = (32, 32, 36, 255)
FG = (235, 235, 240, 255)


def _canvas():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, SIZE - 4, SIZE - 4], radius=16, fill=BG)
    return img, draw


def _triangle(draw, cx, cy, w, h, color, direction=1):
    if direction == 1:
        pts = [(cx - w / 2, cy - h / 2), (cx - w / 2, cy + h / 2), (cx + w / 2, cy)]
    else:
        pts = [(cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy)]
    draw.polygon(pts, fill=color)


def _speaker(draw, cx, cy, color):
    draw.polygon(
        [(cx - 26, cy - 8), (cx - 16, cy - 8), (cx - 2, cy - 20), (cx - 2, cy + 20), (cx - 16, cy + 8), (cx - 26, cy + 8)],
        fill=color,
    )


def icon_play_pause():
    img, draw = _canvas()
    cy = SIZE / 2
    _triangle(draw, SIZE / 2 - 6, cy, 26, 30, FG, direction=1)
    draw.rectangle([SIZE / 2 + 12, cy - 15, SIZE / 2 + 19, cy + 15], fill=FG)
    draw.rectangle([SIZE / 2 + 24, cy - 15, SIZE / 2 + 31, cy + 15], fill=FG)
    return img


def icon_next():
    img, draw = _canvas()
    cy = SIZE / 2
    _triangle(draw, SIZE / 2 - 16, cy, 20, 26, FG, direction=1)
    _triangle(draw, SIZE / 2 + 2, cy, 20, 26, FG, direction=1)
    draw.rectangle([SIZE / 2 + 16, cy - 15, SIZE / 2 + 22, cy + 15], fill=FG)
    return img


def icon_previous():
    img, draw = _canvas()
    cy = SIZE / 2
    _triangle(draw, SIZE / 2 + 16, cy, 20, 26, FG, direction=-1)
    _triangle(draw, SIZE / 2 - 2, cy, 20, 26, FG, direction=-1)
    draw.rectangle([SIZE / 2 - 22, cy - 15, SIZE / 2 - 16, cy + 15], fill=FG)
    return img


def icon_volume_up():
    img, draw = _canvas()
    cy = SIZE / 2
    _speaker(draw, SIZE / 2 - 4, cy, FG)
    draw.line([(SIZE / 2 + 20, cy - 12), (SIZE / 2 + 20, cy + 12)], fill=FG, width=6)
    draw.line([(SIZE / 2 + 8, cy), (SIZE / 2 + 32, cy)], fill=FG, width=6)
    return img


def icon_volume_down():
    img, draw = _canvas()
    cy = SIZE / 2
    _speaker(draw, SIZE / 2 - 4, cy, FG)
    draw.line([(SIZE / 2 + 8, cy), (SIZE / 2 + 32, cy)], fill=FG, width=6)
    return img


def icon_mute():
    img, draw = _canvas()
    cy = SIZE / 2
    _speaker(draw, SIZE / 2 - 8, cy, FG)
    draw.line([(SIZE / 2 + 6, cy - 14), (SIZE / 2 + 30, cy + 14)], fill=FG, width=6)
    draw.line([(SIZE / 2 + 6, cy + 14), (SIZE / 2 + 30, cy - 14)], fill=FG, width=6)
    return img


GENERATORS = {
    "previous": icon_previous,
    "play_pause": icon_play_pause,
    "next": icon_next,
    "volume_down": icon_volume_down,
    "mute": icon_mute,
    "volume_up": icon_volume_up,
}


def generate_all(icon_dir):
    """Renders every media glyph into icon_dir, returns {action: relative_path}."""
    icon_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, generator in GENERATORS.items():
        rel_path = f"icons/media-{name}.png"
        generator().save(icon_dir.parent / rel_path)
        paths[name] = rel_path
    return paths
