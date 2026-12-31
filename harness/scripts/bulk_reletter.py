"""Retypeset approved dialogue in white balloons, preserving original artwork."""
import argparse
import hashlib
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi


def require(condition, message):
    # Safety checks must survive python -O.
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rectangle(box):
    x, y, r, b = box
    return np.s_[y:b, x:r]


def validate_box(box, size, context):
    require(isinstance(box, list) and len(box) == 4 and all(type(i) is int for i in box),
            f"{context}: expected [left, top, right, bottom]")
    x, y, r, b = box
    require(0 <= x < r <= size[0] and 0 <= y < b <= size[1], f"{context}: invalid box {box}")


def validate_page(page, size, cmap):
    protected = page.get("protected", [])
    require(isinstance(protected, list), "protected must be an array")
    for box in protected:
        validate_box(box, size, "protected")
    bubbles = page.get("bubbles")
    require(isinstance(bubbles, list) and bubbles, "bubbles must be a nonempty array")
    ids = set()
    for bubble in bubbles:
        require(isinstance(bubble, dict), "expected bubble object")
        key = bubble.get("id")
        require(isinstance(key, str) and key.strip() and key not in ids, "invalid or duplicate id")
        ids.add(key)
        validate_box(bubble.get("roi"), size, key)
        lines, text = bubble.get("lines"), bubble.get("text")
        require(isinstance(lines, list) and lines and all(
            isinstance(s, str) and s.strip() and s.isprintable() for s in lines),
            f"{key}: expected nonempty printable lines")
        require(isinstance(text, str) and text.replace(" ", "") == "".join(lines).replace(" ", ""),
                f"{key}: lines differ from text")
        require(all(ord(c) in cmap for c in "".join(lines)), f"{key}: missing font glyph")
        for name in ("dx", "dy", "pitch", "size", "tracking_em", "width_ratio", "pad"):
            if name in bubble:
                value = bubble[name]
                require(type(value) in (float, int) and math.isfinite(value), f"{key}: invalid {name}")
                if name in ("pitch", "size", "width_ratio", "pad"):
                    require(value > 0, f"{key}: expected positive {name}")
        require(-0.2 <= bubble.get("tracking_em", 0) <= 1, f"{key}: invalid tracking")
        require(bubble.get("size", 1) <= size[1], f"{key}: invalid font size")


def extract(gray, labels, components, exterior, bubble):
    """Drop crossing components (outlines), then fill from an enclosed glyph."""
    x, y, r, b = bubble["roi"]
    key = bubble["id"]
    ids = []
    for index in np.unique(labels[y:b, x:r]):
        if index:
            v, h = components[index - 1]
            if h.start >= x and h.stop <= r and v.start >= y and v.stop <= b:
                ids.append(index)
    require(ids, f"{key}: no enclosed dark glyphs")
    glyphs = np.isin(labels[y:b, x:r], ids)
    ys, xs = np.nonzero(glyphs)
    box = [x + int(xs.min()), y + int(ys.min()), x + int(xs.max()) + 1, y + int(ys.max()) + 1]
    rows = np.flatnonzero(np.diff(np.r_[0, glyphs.any(axis=1), 0])).reshape(-1, 2) + y
    require(len(rows) == len(bubble["lines"]), f"{key}: detected {len(rows)} rows")

    # A connected group of balloons can extend beyond the local work window.
    left, top, right, bottom = box
    area = [max(0, left - 124), max(0, top - 104),
            min(gray.shape[1], right + 124), min(gray.shape[0], bottom + 104)]
    local = rectangle(area)
    old = np.isin(labels[local], ids)
    allowed = (gray[local] >= 197) | ndi.binary_dilation(old)
    seed = np.zeros_like(old)
    seed.flat[old.argmax()] = True
    interior = ndi.binary_propagation(seed, mask=allowed)
    require(interior[old].all(), f"{key}: disconnected balloon")
    require(not exterior[local][interior].any(), f"{key}: balloon leaks into page margin")
    # The window boundary is never safe, even for a white page margin.
    distance = ndi.distance_transform_edt(np.pad(interior, 1))[1:-1, 1:-1]
    return area, box, rows, old, distance


@lru_cache(maxsize=120)
def get_font(path, axes, px):
    font = ImageFont.truetype(str(path), px)
    if axes:
        font.set_variation_by_axes(list(axes))
    return font


def draw_line(font, text, tracking):
    advances = [font.getlength(c) + tracking for c in text]
    require(min(advances) > 0, "tracking too tight")
    image = Image.new("L", (int(sum(advances)) + font.size * 2, font.size * 3))
    draw = ImageDraw.Draw(image)
    x = font.size * .5
    for char, step in zip(text, advances):
        draw.text((round(x), round(font.size * 1.5)), char, font=font, fill=255, anchor="ls")
        x += step
    bbox = image.getbbox()
    require(bbox, "line has no visible glyphs")
    return image.crop(bbox)


def typeset(font_path, axes, bubble, box, rows, area, distance):
    x, y, r, b = box
    lead = bubble.get("pitch", round(float(np.mean(np.diff(rows[:, 0]))), 1) if len(rows) > 1 else 0)
    cx = (r + x) / 2 - area[0] + bubble.get("dx", 0)
    cy = (b + y) / 2 - area[1] + bubble.get("dy", 0)
    height = float(np.median(rows[:, 1] - rows[:, 0]))
    em = bubble.get("size", height * 1.052)
    shift = bubble.get("tracking_em", -.024)
    for step in range(36):
        px = round(em * 4) - step
        if px <= em * 4 * .77:
            break
        font = get_font(font_path, axes, px)
        lines = [draw_line(font, line, shift * px) for line in bubble["lines"]]
        if max(m.width for m in lines) / 4 > (r - x) * bubble.get("width_ratio", 1.04) + 1:
            continue
        alpha = np.zeros(distance.shape, dtype=np.uint8)
        placed, gaps = [], []
        for i, mask in enumerate(lines):
            w, h = round(mask.width / 4), round(mask.height / 4)
            left = round(cx - w / 2)
            top = round(cy + lead * (i - (len(lines) - 1) / 2) - h / 2)
            if not (w and h and 0 <= left <= alpha.shape[1] - w and 0 <= top <= alpha.shape[0] - h):
                break
            if placed:
                gaps.append(area[1] + top - placed[-1][3])
            alpha[top:top+h, left:left+w] = np.asarray(mask.resize((w, h), Image.Resampling.LANCZOS))
            placed.append([area[0]+left, area[1]+top, area[0]+left+w, area[1]+top+h])
        if len(placed) != len(lines) or not alpha.any() or min(gaps, default=4) < 4:
            continue
        pad = float(distance[alpha > 0].min())
        if pad >= bubble.get("pad", 13):
            return alpha, dict(font_px=px/4, tracking_px=round(shift*px/4, 3), pitch_px=lead,
                               original_height=height, min_ink_gap_px=min(gaps, default=None),
                               min_padding_px=round(pad, 2), lines_xyxy=placed)
    raise ValueError(f"{bubble['id']}: cannot fit lines with required width, spacing and padding")


def process(source, page, out, masks, settings, axes, cmap):
    name = page["file"]
    require(sha(source) == page.get("source_sha256"), f"{name}: source_sha256 mismatch")
    with Image.open(source) as im:
        require(im.format == "PNG" and im.mode == "RGB" and im.n_frames == 1, f"{name}: expected RGB PNG")
        validate_page(page, im.size, cmap)
        original = np.array(im)
        gray = np.asarray(im.convert("L"))
    labels, _ = ndi.label(gray < 190, np.ones((3, 3)))
    components = ndi.find_objects(labels)
    # Compute once over the full page: a tail may leave the crop without being open.
    exterior = ~ndi.binary_fill_holes(gray < 197)
    cleared = original.copy()
    alpha = np.zeros_like(gray)
    safe = np.zeros_like(gray, dtype=bool)
    work = safe.copy()
    protected = safe.copy()
    for region in page.get("protected", []):
        protected[rectangle(region)] = True
    report = []
    for bubble in page["bubbles"]:
        key = bubble["id"]
        area, box, rows, old, distance = extract(gray, labels, components, exterior, bubble)
        local = rectangle(area)
        eroded = distance > settings["erosion_px"]
        require(eroded[old].all(), f"{key}: ink touches unsafe boundary")
        wipe = ndi.binary_dilation(old, iterations=4) & eroded
        sample = ndi.binary_dilation(wipe, iterations=4) & ~wipe & eroded
        require(sample.any(), f"{key}: no background sample")
        background = np.median(original[local][sample], axis=0).astype("uint8")
        require(background.min() >= 246, f"{key}: expected a white balloon")
        ink, metrics = typeset(settings["font"], axes, bubble, box, rows, area, distance)
        typed = ink > 0
        touched = typed | wipe
        require(eroded[touched].all(), f"{key}: unsafe placement")
        require(not work[local][touched].any(), f"{key}: overlapping edits")
        require(not protected[local][touched].any(), f"{key}: protected region")
        cleared[local][wipe] = background
        require((cleared[local][old] == background).all(), f"{key}: old glyphs remain")
        safe[local] |= eroded
        work[local] |= touched
        alpha[local][typed] = ink[typed]
        report.append(dict(bubble, original_bbox=box, bg_rgb=background.tolist(),
                           old_ink_px=int(old.sum()), new_ink_px=int(typed.sum()),
                           old_remaining_dark_px=int((cleared[local][old] < 235).any(axis=-1).sum()),
                           typesetting=metrics))

    target = out / name
    result = Image.fromarray(cleared)
    result.paste(settings["ink"], (0, 0, *result.size), Image.fromarray(alpha))
    result.save(target)
    with Image.open(target) as check:
        diff = np.any(original != np.asarray(check), axis=2)
    require(not (diff & (~safe | ~work | protected)).any(), f"{name}: pixel protection failed")
    for kind, pixels in (("safe", safe), ("work", work), ("blank", cleared)):
        Image.fromarray(pixels).save(masks / f"{source.stem}_{kind}.png")
    return dict(file=name, source_sha256=page["source_sha256"], output_sha256=sha(target),
                reference=page.get("reference"), dialogues=report, changed_pixels=int(diff.sum()),
                protected_changed_px=int(diff[protected].sum()), outside_mask_changed_px=int(diff[~safe].sum()),
                outside_work_changed_px=int(diff[~work].sum()))


def run(input_dir, balloons_json, out_dir, manifest_out, font=None, weight=None):
    root, out, manifest = (Path(p).resolve() for p in (input_dir, out_dir, manifest_out))
    masks = manifest.parent / "masks"
    require(root.is_dir(), "missing input directory")
    for dest in (out, masks, manifest):
        require(not dest.is_relative_to(root) and not dest.exists(), f"use a fresh destination: {dest}")
    require(manifest.suffix.lower() == ".json" and not manifest.is_relative_to(out)
            and not out.is_relative_to(masks) and not masks.is_relative_to(out),
            "keep the JSON manifest and masks outside the output directory")
    config = Path(balloons_json).resolve()
    cfg = json.loads(config.read_text(encoding="utf-8-sig"))
    require(isinstance(cfg, dict) and isinstance(cfg.get("pages"), list) and cfg["pages"],
            "pages must be a nonempty array")
    font = Path(font) if font is not None else cfg.get("font")
    require(isinstance(font, (str, Path)) and str(font).strip(), "provide --font or JSON font")
    path = Path(font).resolve() if isinstance(font, Path) else (config.parent / font).resolve()
    weight = cfg.get("weight", 800) if weight is None else weight
    erosion = cfg.get("erosion_px", 6)
    ink = cfg.get("ink", "#111111")
    require(type(weight) is int and 1 <= weight <= 1000, "invalid weight")
    require(type(erosion) is int and erosion >= 1, "invalid erosion_px")
    require(isinstance(ink, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", ink)
            and max(bytes.fromhex(ink[1:])) < 190, "expected dark #RRGGBB ink")
    settings = dict(font=str(path), weight=weight, erosion_px=erosion, ink=ink)
    with TTFont(path) as face:
        cmap = face.getBestCmap()
        require(cmap, "font has no Unicode map")
        variations = face["fvar"].axes if "fvar" in face else []
        if any(a.axisTag == "wght" for a in variations):
            axis = next(a for a in variations if a.axisTag == "wght")
            require(axis.minValue <= weight <= axis.maxValue, "weight outside font range")
        else:
            require("OS/2" in face and face["OS/2"].usWeightClass == weight,
                    "static font weight mismatch")
        axes = tuple(weight if a.axisTag == "wght" else a.defaultValue for a in variations)

    pages, seen = [], set()
    out.parent.mkdir(parents=True, exist_ok=True)
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp, TemporaryDirectory(dir=manifest.parent) as qa:
        staged = Path(temp) / "pages"
        staged.mkdir()
        staged_masks = Path(qa) / "masks"
        staged_masks.mkdir()
        for page in cfg["pages"]:
            require(isinstance(page, dict), "expected page object")
            name = page.get("file")
            require(isinstance(name, str) and name.lower().endswith(".png")
                    and not re.search(r"[/\\:]", name) and name.casefold() not in seen,
                    f"invalid or duplicate PNG basename: {name}")
            seen.add(name.casefold())
            source = root / name
            require(source.resolve().parent == root, f"source outside input directory: {name}")
            pages.append(process(source, page, staged, staged_masks, settings, axes, cmap))
        report = dict(settings=settings, font_sha256=sha(path), total_pages=len(pages),
                      total_bubbles=sum(len(p["dialogues"]) for p in pages), pages=pages)
        staged.rename(out)
        staged_masks.rename(masks)
        with manifest.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("input-dir", "balloons-json", "out-dir", "manifest-out"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--font", type=Path)
    parser.add_argument("--weight", type=int)
    args = parser.parse_args()
    try:
        result = run(**vars(args))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"{result['total_pages']} pages, {result['total_bubbles']} balloons")


if __name__ == "__main__":
    main()
