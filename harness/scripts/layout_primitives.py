"""Geometry for text-free comic layout guides. Coordinates are in output pixels."""
from pathlib import Path

from PIL import Image, ImageDraw

W, H = 1024, 1536
S = 2
BG_WHITE = (255, 255, 255)
PANEL_FILL = (246, 247, 249)
BORDER = (26, 26, 26)
BORDER_WIDTH = 5
PREVIEW = "_preview_grid.png"


def new_canvas():
    return Image.new("RGB", (W * S, H * S), BG_WHITE)


def save_canvas(canvas, path):
    path = Path(path)
    if canvas.size != (W * S, H * S) or canvas.mode != "RGB":
        raise ValueError("Use new_canvas() for a 2x RGB canvas")
    if path.name.lower() == PREVIEW or path.suffix.lower() != ".png":
        raise ValueError("Use an individual page PNG filename")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        canvas.resize((W, H), Image.Resampling.LANCZOS).save(stream, "PNG")
    return path


def scale_pts(points):
    return [(x * S, y * S) for x, y in points]


def draw_segment(draw, start, end, color=BORDER, width=BORDER_WIDTH):
    points = scale_pts([start, end])
    draw.line(points, fill=color, width=width * S)
    r = width * S / 2
    for x, y in points:
        draw.ellipse((x - r, y - r, x + r, y + r), fill=color)


def draw_closed_polygon(draw, pts, fill=PANEL_FILL, outline=BORDER, width=BORDER_WIDTH):
    if len(pts) < 3:
        raise ValueError("A panel needs at least three vertices")
    draw.polygon(scale_pts(pts), fill=fill)
    if outline is not None and width > 0:
        for i, start in enumerate(pts):
            draw_segment(draw, start, pts[(i + 1) % len(pts)], outline, width)


def draw_open_upper_right_rect(draw, x0, y0, x1, y1, gap_x=125, gap_y=120):
    if not (0 < gap_x < x1 - x0 and 0 < gap_y < y1 - y0):
        raise ValueError("Corner gaps must fit inside the panel")
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    draw.polygon(scale_pts(corners), fill=PANEL_FILL)
    draw_segment(draw, (x0, y0), (x1 - gap_x, y0))
    draw_segment(draw, (x1, y0 + gap_y), (x1, y1))
    draw_segment(draw, (x1, y1), (x0, y1))
    draw_segment(draw, (x0, y1), (x0, y0))


def make_preview_grid(files, out_dir, columns=3):
    """Review only. Never pass this contact sheet as an image reference."""
    paths = [Path(p) for p in files]
    if not paths or columns < 1:
        raise ValueError("Expected page paths and a positive column count")
    cols = min(columns, len(paths))
    rows = (len(paths) + cols - 1) // cols
    w, h, pad = 320, 480, 20
    grid = Image.new("RGB", (cols * (w + pad) + pad, rows * (h + pad) + pad),
                     (210, 214, 220))
    draw = ImageDraw.Draw(grid)
    for index, path in enumerate(paths):
        with Image.open(path) as page:
            if (path.name.lower() == PREVIEW or page.format != "PNG"
                    or page.size != (W, H) or page.mode != "RGB"):
                raise ValueError(f"Invalid guide: {path}")
            x = pad + index % cols * (w + pad)
            y = pad + index // cols * (h + pad)
            grid.paste(page.resize((w, h), Image.Resampling.LANCZOS), (x, y))
            draw.rectangle((x - 1, y - 1, x + w, y + h), outline=(90, 96, 108))
    path = Path(out_dir) / PREVIEW
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        grid.save(stream, "PNG")
    return path
