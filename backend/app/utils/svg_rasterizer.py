import io
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont


def _parse_hex(color: str, fallback: Tuple[int, int, int] = (226, 232, 240)) -> Tuple[int, int, int]:
    c = (color or "").strip()
    if c.startswith("#") and len(c) == 7:
        try:
            return (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16))
        except ValueError:
            return fallback
    return fallback


def _get_font(size: int) -> ImageFont.ImageFont:
    for path in (
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    ):
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=max(10, size))
            except OSError:
                pass
    try:
        return ImageFont.load_default(size=max(10, size))
    except TypeError:
        return ImageFont.load_default()


def _num(val: str | None, default: float = 0.0) -> float:
    if val is None:
        return default
    try:
        return float(val)
    except ValueError:
        return default


def svg_file_to_png_bytes(svg_path: Path) -> bytes:
    """
    Rasterize generated SVG visual evidence into PNG bytes using Pillow
    so multimodal VLMs inspect rendered pixels rather than raw XML coordinates.
    """
    xml_text = svg_path.read_text(encoding="utf-8")
    root = ET.fromstring(xml_text)

    w = int(_num(root.attrib.get("width"), 800))
    h = int(_num(root.attrib.get("height"), 520))
    img = Image.new("RGB", (w, h), (15, 18, 24))
    draw = ImageDraw.Draw(img)

    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "rect":
            x = _num(elem.attrib.get("x"), 0)
            y = _num(elem.attrib.get("y"), 0)
            rw = _num(elem.attrib.get("width"), 0)
            rh = _num(elem.attrib.get("height"), 0)
            fill = elem.attrib.get("fill", "none")
            stroke = elem.attrib.get("stroke", "none")
            sw = int(round(_num(elem.attrib.get("stroke-width"), 1)))
            fill_rgb = _parse_hex(fill) if fill != "none" else None
            stroke_rgb = _parse_hex(stroke) if stroke != "none" else None
            if rw > 0 and rh > 0:
                draw.rectangle([(x, y), (x + rw, y + rh)], fill=fill_rgb, outline=stroke_rgb, width=sw)
        elif tag == "circle":
            cx = _num(elem.attrib.get("cx"), 0)
            cy = _num(elem.attrib.get("cy"), 0)
            r = _num(elem.attrib.get("r"), 0)
            fill = elem.attrib.get("fill", "none")
            stroke = elem.attrib.get("stroke", "none")
            sw = int(round(_num(elem.attrib.get("stroke-width"), 1)))
            fill_rgb = _parse_hex(fill) if fill != "none" else None
            stroke_rgb = _parse_hex(stroke) if stroke != "none" else None
            if r > 0:
                draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=fill_rgb, outline=stroke_rgb, width=sw)
        elif tag == "line":
            x1 = _num(elem.attrib.get("x1"), 0)
            y1 = _num(elem.attrib.get("y1"), 0)
            x2 = _num(elem.attrib.get("x2"), 0)
            y2 = _num(elem.attrib.get("y2"), 0)
            stroke = _parse_hex(elem.attrib.get("stroke", "#94a3b8"))
            sw = max(1, int(round(_num(elem.attrib.get("stroke-width"), 2))))
            draw.line([(x1, y1), (x2, y2)], fill=stroke, width=sw)
        elif tag == "path":
            d = elem.attrib.get("d", "")
            stroke = _parse_hex(elem.attrib.get("stroke", "#94a3b8"))
            sw = max(1, int(round(_num(elem.attrib.get("stroke-width"), 2))))
            # Support M/L polylines and approximate A arcs cleanly
            nums = [float(n) for n in re.findall(r"[-+]?\d*\.?\d+", d)]
            if "A" in d and len(nums) >= 7:
                sx, sy, rx, ry, _, _, ex, ey = nums[:8]
                # Draw chord/arc approximation using center heuristic or direct segment
                draw.line([(sx, sy), (ex, ey)], fill=stroke, width=sw)
            elif len(nums) >= 4:
                pts = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
                draw.line(pts, fill=stroke, width=sw)
        elif tag == "text":
            x = _num(elem.attrib.get("x"), 0)
            y = _num(elem.attrib.get("y"), 0)
            font_size = int(_num(elem.attrib.get("font-size"), 13))
            fill = _parse_hex(elem.attrib.get("fill", "#e2e8f0"))
            anchor = elem.attrib.get("text-anchor", "start")
            content = "".join(elem.itertext()).strip()
            if content:
                font = _get_font(font_size)
                bbox = draw.textbbox((0, 0), content, font=font)
                tw = bbox[2] - bbox[0]
                th = bbox[3] - bbox[1]
                tx = x - tw / 2 if anchor == "middle" else (x - tw if anchor == "end" else x)
                draw.text((tx, y - th), content, fill=fill, font=font)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
