"""Read selected facts and visible marks back from a proof. No plotting dependencies."""

import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path

import pymupdf as pdf

MM = 25.4 / 72


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).replace("−", "-").split())


def occurrences(text, phrase):
    """Match a literal in context. Don't accept 2 inside 12, -2 or 2.1."""
    value = normalize(phrase)
    before = r"(?<!\w)" if value[0].isalnum() else ""
    if value[0].isdigit():
        before += r"(?<![+.\-])"
    after = r"(?!\w)" if value[-1].isalnum() else ""
    if value[-1].isdigit():
        after += r"(?!\.\d)"
    return len(re.findall(before + re.escape(value) + after, normalize(text)))


class Render:
    """Test the *composite* at up to 600 ppi, including annotations and clipping."""

    def __init__(self, page):
        self.scale = min(600 / 72, 4800 / max(page.rect.width, page.rect.height))
        self.image = page.get_pixmap(
            matrix=pdf.Matrix(self.scale, self.scale),
            colorspace=pdf.csRGB,
            alpha=False,
            annots=True,
        )

        self.samples = self.image.samples_mv

    def patch(self, rect):
        area = (rect * self.scale).irect & self.image.irect
        if area.is_empty:
            return b""
        stride = self.image.stride
        return b"".join(
            self.samples[y * stride + area.x0 * 3 : y * stride + area.x1 * 3]
            for y in range(area.y0, area.y1)
        )

    def visible(self, rect, expected="contrast"):
        data = self.patch(rect)
        if not data:
            return False
        if expected == "contrast":
            return any(max(c) - min(c) >= 6 for c in (data[i::3] for i in range(3)))
        # A solid swatch or symbol should retain some interior pixels. Use the
        # *composited* color for translucent marks. Do not match one stray pixel.
        red, green, blue = bytes.fromhex(expected[1:])
        hits = 0
        for i in range(0, len(data), 3):
            if (
                abs(data[i] - red) <= 12
                and abs(data[i + 1] - green) <= 12
                and abs(data[i + 2] - blue) <= 12
            ):
                hits += 1
                if hits >= 3:
                    return True
        return False


def mark_boxes(page, drawings):
    """Heuristic for repeated small filled or outlined shapes. Never assume these are data."""
    candidates = []
    for d in drawings:
        area = pdf.Rect(d["rect"])
        items = d["items"]
        if not items:
            continue
        filled = d.get("fill") and d.get("fill_opacity", 1) > 0 and min(d["fill"]) < 0.97
        closed = (
            d.get("closePath")
            or items[0][0] in ("re", "qu")
            or (len(items) >= 2 and items[0][1] == items[-1][-1])
        )
        ring = (
            closed and d.get("color") and d.get("stroke_opacity", 1) > 0 and min(d["color"]) < 0.97
        )
        if (
            (filled or ring)
            and 1 <= min(area.width, area.height) <= max(area.width, area.height) <= 18
            and 0.55 <= area.width / area.height <= 1.8
        ):
            key = (round(area.width, 1), round(area.height, 1), len(d["items"]))
            # Include the outline and a narrow rim to avoid mistaking an
            # opaque, solid square's own uniform interior for an occluder.
            pad = (d.get("width") or 0) / 2 + 0.2
            candidates.append((key, (area + (-pad, -pad, pad, pad)) * page.rotation_matrix))
    counts = Counter(k for k, _ in candidates)
    return [box for key, box in candidates if counts[key] >= 3]


def screen_marks(boxes, render):
    # Bound work on vector heatmaps. A subsample cannot certify visibility.
    step = max(1, math.ceil(len(boxes) / 10000))
    sample = boxes[::step]
    flat = sorted(
        {
            tuple(round(v * MM, 2) for v in ((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2))
            for b in sample
            if not render.visible(b)
        }
    )
    return {
        "candidates": len(boxes),
        "screened": len(sample),
        "flat_centers_mm": [list(center) for center in flat],
    }


def load_checks(path):
    checks = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(checks, list) or not checks:
        raise ValueError("Provide a nonempty JSON array of evidence checks.")
    seen = set()
    for i, check in enumerate(checks, 1):
        if not isinstance(check, dict) or set(check) - {
            "id",
            "target",
            "expect",
            "box_mm",
            "count",
        }:
            raise ValueError(f"Check {i} has an invalid format or unknown field.")
        label, target, expect = (check.get(k) for k in ("id", "target", "expect"))
        if not isinstance(label, str) or not label.strip() or label in seen:
            raise ValueError(f"Check {i} needs a distinct, nonempty id.")
        seen.add(label)
        if (
            target not in ("pdf", "caption", "alt", "mark")
            or not isinstance(expect, str)
            or not expect.strip()
        ):
            raise ValueError(f"{label} needs a target and expected text or mark.")
        if "box_mm" in check:
            box = check["box_mm"]
            if (
                target not in ("pdf", "mark")
                or not isinstance(box, list)
                or len(box) != 4
                or not all(type(v) in (int, float) and math.isfinite(v) for v in box)
                or not (0 <= box[0] < box[2] and 0 <= box[1] < box[3])
            ):
                raise ValueError(f"{label} needs a valid PDF region in millimeters.")
        if target == "mark":
            if (
                "box_mm" not in check
                or ("count" in check and (type(check["count"]) is not int or check["count"] != 0))
                or not (expect == "contrast" or re.fullmatch(r"#[0-9a-fA-F]{6}", expect))
            ):
                raise ValueError(
                    f"{label} needs box_mm and contrast or #RRGGBB. Only count 0 is allowed for forbidden marks."
                )
        elif "count" in check and (type(check["count"]) is not int or check["count"] < 0):
            raise ValueError(f"{label} needs a nonnegative integer count.")
    return checks


def printed_text(page, render, region=None):
    """Discard invisible text and glyphs over a blank patch, including masked signs."""
    clip = region * page.derotation_matrix if region is not None else None
    blocks = page.get_text("rawdict", flags=pdf.TEXTFLAGS_TEXT, clip=clip)["blocks"]
    lines = []
    for block in blocks:
        for line in block.get("lines", []):
            chars = []
            for span in line["spans"]:
                if not span.get("alpha", 255) or not span.get("char_flags", 16) & 24:
                    continue
                for glyph in span["chars"]:
                    box = pdf.Rect(glyph["bbox"]) * page.rotation_matrix
                    char = glyph["c"]
                    chars.append(char if char.isspace() or render.visible(box) else " ")
            lines.append("".join(chars))
    return " ".join(lines)


def check_evidence(page, render, checks, caption, alt):
    texts = {"caption": caption, "alt": alt}
    findings = []
    for c in checks:
        name, target, expected = (c[k] for k in ("id", "target", "expect"))
        region = page.rect
        if "box_mm" in c:
            region = pdf.Rect([v / MM for v in c["box_mm"]])
            if not (page.rect + (-0.01, -0.01, 0.01, 0.01)).contains(region):
                raise ValueError(f"{name} extends past the native page.")
        if target == "mark":
            if render.visible(region, expected) != (c.get("count") != 0):
                if c.get("count") == 0:
                    findings.append(f"{name} · unexpected {expected} in region {c['box_mm']} mm.")
                    continue
                findings.append(f"{name} · inspect {expected} in region {c['box_mm']} mm.")
            continue
        if target == "pdf" and "box_mm" in c:
            text = printed_text(page, render, region)
        else:
            if target == "pdf" and target not in texts:
                texts[target] = printed_text(page, render)
            text = texts[target]
            if text is None:
                raise ValueError(f"{name} requires --{target}.")
        found = occurrences(text, expected)
        matches = found == c["count"] if "count" in c else found > 0
        if not matches:
            need = c.get("count", "at least one")
            findings.append(
                f"{name} · {target} contains {found} matches for {expected!r}, expected {need}."
            )
    return findings
