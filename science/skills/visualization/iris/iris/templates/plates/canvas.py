"""Physical layout and drawing primitives. All positions are in mm from the upper left."""

import csv
import math
import warnings
from functools import lru_cache
from pathlib import Path

import numpy as np
from matplotlib import colors, font_manager, patches, rcParams
from matplotlib import pyplot as plt
from matplotlib.path import Path as VectorPath
from matplotlib.textpath import TextToPath
from pypubfigs import theme_simple

from color_metrics import palette as palette

PT = 72 / 25.4
INK, MID, RULE = "#202020", "#444444", "#bbc2c5"
ROOT = Path(__file__).resolve().parents[2]
with (ROOT / "references/journal-profiles.csv").open(encoding="utf-8") as f:
    PROFILES = {r["journal"]: r for r in csv.DictReader(f)}
SHAPES = ("circle", "triangle", "square", "diamond", "down", "plus", "cross")
DEFAULT_ROLES = {
    "first": ("contrast_three", 1, "circle"),
    "second": ("contrast_three", 2, "triangle"),
    "third": ("contrast_three", 3, "square"),
    "plant": ("muted_nine", 2, "diamond"),
}


def require(test, message):
    if not test:
        raise ValueError(message)


def finite(x, field):
    try:
        v = float(x)
    except (TypeError, ValueError):
        raise ValueError(f"{field} requires a finite number, got {x!r}.") from None
    require(math.isfinite(v) and not isinstance(x, bool), f"Check {field}. Use a finite number.")
    return v


def positive(x, field):
    v = finite(x, field)
    require(v > 0, f"Expected a positive {field}.")
    return v


def whole(x, field):
    v = finite(x, field)
    require(v.is_integer(), f"{field} requires an integer.")
    return int(v)


def label(x, field="label"):
    require(
        isinstance(x, str) and x.strip() and x.isprintable(),
        f"Check {field}. Use one nonempty line of text.",
    )
    return x.strip()


def allowed(row, keys, where):
    require(isinstance(row, dict), f"{where} must be a JSON object.")
    extra = sorted(set(row) - set(keys))
    require(
        not extra,
        f"Unknown {where} field {', '.join(extra)}. Choose from {', '.join(sorted(keys))}.",
    )


def unique(rows, *fields):
    seen = set()
    for r in rows:
        key = tuple(label(r[f], f) for f in fields)
        require(
            key not in seen, f"Duplicate {' + '.join(fields)} {key}. Check joins and replicates."
        )
        seen.add(key)


def num(x, digits=2, sign=False):
    v = round(float(x), digits) or 0.0
    s = f"{v:.{digits}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return ("+" if sign and v > 0 else "") + s.replace("-", "−")


def tint(c, f):
    return tuple(1 - f * (1 - v) for v in colors.to_rgb(c))


def shade(c, f=0.65):
    return tuple(f * v for v in colors.to_rgb(c))


@lru_cache(maxsize=1024)
def text_width(font, s, size, bold, italic):
    fp = font_manager.FontProperties(
        family=[font],
        size=size,
        weight="bold" if bold else "normal",
        style="italic" if italic else "normal",
    )
    return (
        max(
            TextToPath().get_text_width_height_descent(x, fp, False)[0] for x in str(s).splitlines()
        )
        / PT
    )


class Style:
    """Resolve reusable names once. Record only the roles used by a figure."""

    def __init__(self, journal="general", width=None, settings=None):
        cfg = settings or {}
        allowed(cfg, ("font", "roles", "measures", "terms", "panel_case"), "paper style")
        require(journal in PROFILES, f"Unknown journal profile {journal}.")
        self.profile = p = PROFILES[journal]
        self.journal = journal
        widths = [float(v) for v in p["widths_mm"].split("|") if v]
        self.width = finite(width if width is not None else max(widths or [178]), "width")
        require(
            85 <= self.width <= 195,
            "These layouts cover 85–195 mm. Split or redesign smaller placements.",
        )
        if widths:
            require(
                any(abs(self.width - v) < 0.1 for v in widths),
                f"Use a supported width for {journal} in mm ({p['widths_mm']}) or choose general.",
            )
        self.compact = self.width < 145
        self.small = 7 if journal == "general" else 6.4
        self.body = 7.6 if journal == "general" else 7
        self.panel = float(p["panel_pt"] or 9)
        self.max_height = float(p["max_height_mm"] or 235)
        self.min_dot = max(1.8, float(p["min_marker_pt"] or 0) / PT + 0.05)
        self.case = cfg.get("panel_case", "lower" if p["panel_case"] == "any" else p["panel_case"])
        require(
            self.case in ("lower", "upper") and p["panel_case"] in ("any", self.case),
            "Panel case conflicts with the selected journal profile.",
        )
        fallback = next(
            f
            for f in ("Arial", "Liberation Sans", "DejaVu Sans")
            if f in {x.name for x in font_manager.fontManager.ttflist}
        )
        self.font = label(cfg.get("font", fallback), "font")
        font_manager.findfont(
            font_manager.FontProperties(family=[self.font]), fallback_to_default=False
        )
        theme_simple(base_size=self.body)
        rcParams.update(
            {
                "font.family": [self.font],
                "pdf.fonttype": 42,
                "svg.fonttype": "none",
                "svg.hashsalt": "science-skills",
                "savefig.bbox": None,
                "text.usetex": False,
                "text.parse_math": False,
                "image.composite_image": False,
                "axes.grid": False,
            }
        )
        self.roles = {}
        self.terms = cfg.get("terms", {})
        self.measures = cfg.get("measures", {})
        self.used = {
            "identities": {},
            "roles": {},
            "measures": {},
            "terms": {},
            "font": self.font,
            "case": self.case,
            "body_pt": self.body,
        }
        for key in ("roles", "terms", "measures"):
            require(isinstance(cfg.get(key, {}), dict), f"{key} must be a JSON object.")
        for name, options in cfg.get("roles", {}).items():
            label(name)
            allowed(options, ("palette", "index", "symbol", "label"), f"role {name}")
            family, slot, shape = DEFAULT_ROLES.get(name, ("contrast_three", 1, "circle"))
            family = label(options.get("palette", family))
            slot = whole(options.get("index", slot), "palette index")
            shape = options.get("symbol", shape)
            require(
                shape in SHAPES and 1 <= slot <= len(palette(family)),
                f"Invalid symbol or one-based palette index for {name}.",
            )
            self.roles[name] = (family, slot, shape)
            if "label" in options:
                require(
                    name not in self.terms or self.terms[name] == options["label"],
                    f"Conflicting label for {name}.",
                )
                self.terms = {**self.terms, name: label(options["label"])}
        for key, text in self.terms.items():
            label(key)
            label(text)
        for key, m in self.measures.items():
            allowed(m, ("label", "unit", "limits"), f"measure {key}")
            label(m.get("label"))
            label(m.get("unit"))
            if "limits" in m:
                limits = m["limits"]
                require(
                    isinstance(limits, list)
                    and len(limits) == 2
                    and finite(limits[0], key) < finite(limits[1], key),
                    f"Check the two limits of {key}.",
                )

    def role(self, name):
        require(
            name in self.roles or name in DEFAULT_ROLES, f"Define role {name!r} in the paper style."
        )
        family, slot, shape = self.roles.get(name, DEFAULT_ROLES.get(name))
        color = palette(family)[slot - 1]
        self.used["roles"][name] = {
            "color": color,
            "symbol": shape,
            "palette": family,
            "index": slot,
        }
        return color, shape

    def identity(self, key, color, shape):
        """Track actual encodings separately from the palette defaults."""
        item = {"color": color, "symbol": shape}
        require(self.used["identities"].get(key, item) == item, f"Conflicting encodings for {key}.")
        self.used["identities"][key] = item
        return color, shape

    def term(self, key, default=None):
        value = label(self.terms.get(key, default or key))
        require(
            self.used["terms"].get(key, value) == value, f"Conflicting display terms for {key}."
        )
        self.used["terms"][key] = value
        return value

    def measure(self, key, default, unit, values, include_zero=False, limits=None):
        label(key, "measure key")
        spec = self.measures.get(key, {})
        title = label(spec.get("label", default))
        units = label(spec.get("unit", unit))
        require(
            units == unit or unit == "units",
            f"Unit conflict for {key}. Convert the data and declare the same unit in the settings and style.",
        )
        bounds = spec.get("limits", limits)
        xs = list(values)
        require(
            bounds is None or isinstance(bounds, (list, tuple)) and len(bounds) == 2,
            f"Supply lower and upper limits for {key}.",
        )
        require(
            len(xs) > 0 and all(math.isfinite(x) for x in xs), f"No finite observations for {key}."
        )
        if include_zero:
            xs.append(0.0)
        if bounds is None:
            a, b = min(xs), max(xs)
            d = b - a or max(1, abs(a) * 0.2)
            bounds = (a - d * 0.075, b + d * 0.075) if b != a else (a - d * 0.5, b + d * 0.5)
        lo, hi = (finite(v, "axis bound") for v in bounds)
        require(
            lo < hi and lo <= min(xs) <= max(xs) <= hi,
            f"Range for {key} would hide evidence. Check units or extend the shared limits.",
        )
        require(
            key not in self.used["measures"],
            f"Use a distinct key for each measured quantity. Duplicate {key!r}.",
        )
        self.used["measures"][key] = {
            "label": title,
            "unit": units,
            "limits": [lo, hi],
            "shared": "limits" in spec,
        }
        return f"{title} ({units})", (lo, hi)

    def extent(self, s, size=None, bold=False, italic=False):
        return text_width(self.font, str(s), size or self.body, bold, italic)

    def wrap(self, s, width, size=None, bold=False, lines=3):
        words = str(s).split()
        parts = []
        for word in words:
            require(
                self.extent(word, size, bold) <= width,
                f"Label {word!r} is wider than {width:g} mm. Add a short display name or use a wider layout.",
            )
            if parts and self.extent(parts[-1] + " " + word, size, bold) <= width:
                parts[-1] += " " + word
            else:
                parts.append(word)
        require(
            len(parts) <= lines,
            f"Label {s!r} needs more than {lines} lines. Use a shorter term or a wider layout.",
        )
        return "\n".join(parts)


def scale(lo, hi, left, right):
    require(hi > lo and math.isfinite(hi - lo), "Check axis range.")
    return lambda v: left + (right - left) * ((v - lo) / (hi - lo))


def ticks(limits, n=4):
    from matplotlib.ticker import MaxNLocator

    a, b = limits
    return [
        float(v)
        for v in MaxNLocator(nbins=n, steps=[1, 2, 2.5, 5, 10]).tick_values(a, b)
        if a <= v <= b
    ]


def tick_labels(v):
    t = list(v)
    for k in range(7):
        words = [num(x, k) for x in t]
        if len(set(words)) == len(t) and all(
            abs(float(q.replace("−", "-")) - x) < 1e-10 * max(1, abs(x)) for x, q in zip(t, words)
        ):
            return words
    words = [f"{x:.3g}" for x in t]
    require(len(words) == len(set(words)), "Rescale the measurement to make tick labels distinct.")
    return words


def lanes(values, spacing, keys=None):
    """Minimum number of lanes for equal-width marks on one axis, no jitter."""
    require(spacing > 0 and all(math.isfinite(v) for v in values), "Check spacing or coordinates.")
    ids = keys if keys is not None else list(range(len(values)))
    require(len(ids) == len(values), "One key per mark is required.")
    ends = []
    slots = [0] * len(values)
    for j in sorted(range(len(values)), key=lambda j: (values[j], ids[j])):
        lane = next(
            (k for k, last in enumerate(ends) if values[j] - last >= spacing - 1e-9), len(ends)
        )
        if lane == len(ends):
            ends.append(values[j])
        else:
            ends[lane] = values[j]
        slots[j] = lane
    return slots, len(ends)


def label_lanes(items, gap=1.1):
    """Items are (left, right, stable key). Return lanes indexed by key."""
    ends = []
    result = {}
    for a, b, key in sorted(items):
        require(key not in result and a <= b, "Invalid label span.")
        k = next((i for i, e in enumerate(ends) if e + gap <= a), len(ends))
        if k == len(ends):
            ends.append(b)
        else:
            ends[k] = b
        result[key] = k
    return result, len(ends)


class Canvas:
    def __init__(self, style, height):
        self.s = style
        self.w = style.width
        self.h = height
        require(
            20 <= height <= style.max_height + 0.01,
            f"The selected arrangement needs {height:.1f} mm of height. Widen the figure, group records into separate panels, or provide an overview and a detail.",
        )
        self.fig = plt.figure(figsize=(self.w / 25.4, height / 25.4), facecolor="white")
        self.ax = self.fig.add_axes([0, 0, 1, 1], xlim=(0, self.w), ylim=(height, 0))
        self.ax.axis("off")
        self.art = []
        self.labels = []
        self.panels = ""
        self.evidence = []
        self._order = 1

    def z(self):
        self._order += 1
        return self._order

    def text(
        self,
        x,
        y,
        value,
        size=None,
        align="center",
        bold=False,
        c=INK,
        italic=False,
        gid=None,
        rotation=0,
        span=None,
    ):
        size = size or self.s.body
        value = str(value)
        if span is not None:
            require(
                self.s.extent(value, size, bold, italic) <= span + 0.1,
                f"{value!r} does not fit in {span:.1f} mm. Try a shorter label or wider layout.",
            )
        obj = self.ax.text(
            x,
            y,
            value,
            ha=align,
            va="center",
            fontsize=size,
            fontweight="bold" if bold else "normal",
            style="italic" if italic else "normal",
            color=c,
            gid=gid,
            rotation=rotation,
            linespacing=1.12,
            zorder=self.z(),
        )
        self.labels.append(obj)
        return obj

    def heading(self, x, y, value, end, tag=True):
        if tag:
            require(len(self.panels) < 26, "Split the plate before adding another panel letter.")
            letter = chr(97 + len(self.panels))
            if self.s.case == "upper":
                letter = letter.upper()
            self.panels += letter
            self.text(x, y, letter, self.s.panel, "left", True, gid=f"panel-{letter}")
            x += 5
        self.text(x, y, value, align="left", bold=True, span=end - x)

    def line(self, points, c=INK, lw=0.65, dash=False, gid=None):
        xs, ys = zip(*points, strict=True)
        return self.ax.plot(
            xs,
            ys,
            color=c,
            linewidth=lw,
            solid_capstyle="butt",
            solid_joinstyle="round",
            linestyle=(0, (3, 2)) if dash else "-",
            gid=gid,
            zorder=self.z(),
        )[0]

    def rule(self, x, y, u, v, c=RULE, lw=0.55, dash=False, gid=None):
        return self.line([(x, y), (u, v)], c, lw, dash, gid)

    def patch(self, p, fc, ec, lw, gid=None, dash=False):
        p.set_facecolor(fc)
        p.set_edgecolor(ec)
        p.set_linewidth(lw)
        p.set_gid(gid)
        p.set_joinstyle("round")
        p.set_zorder(self.z())
        if dash:
            p.set_linestyle((0, (3, 2)))
        self.ax.add_patch(p)
        return p

    def box(self, x, y, w, h, fc="white", ec="none", lw=0.6, r=0, gid=None, dash=False):
        p = (
            patches.FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}")
            if r
            else patches.Rectangle((x, y), w, h)
        )
        return self.patch(p, fc, ec, lw, gid, dash)

    def oval(self, x, y, w, h, fc="white", ec="none", lw=0.6, gid=None, angle=0, dash=False):
        return self.patch(patches.Ellipse((x, y), w, h, angle=angle), fc, ec, lw, gid, dash)

    def poly(self, points, fc="none", ec=INK, lw=0.6, gid=None):
        return self.patch(patches.Polygon(points, closed=True), fc, ec, lw, gid)

    def curve(self, pts, fc="none", ec=INK, lw=0.6, gid=None, dash=False):
        require((len(pts) - 1) % 3 == 0, "Expected triples of Bézier control points.")
        p = VectorPath(pts, [VectorPath.MOVETO] + [VectorPath.CURVE4] * (len(pts) - 1))
        return self.patch(patches.PathPatch(p, capstyle="round"), fc, ec, lw, gid, dash)

    def dot(self, x, y, d, c, shape="circle", open=False, gid=None):
        r = d / 2
        fc = "white" if open else c
        ec = shade(c, 0.65) if open or max(colors.to_rgb(c)) > 0.8 else c
        if shape == "circle":
            return self.oval(x, y, d, d, fc, ec, 0.58, gid)
        if shape == "square":
            return self.box(x - r, y - r, d, d, fc, ec, 0.58, 0, gid)
        if shape == "diamond":
            return self.poly([(x - r, y), (x, y - r), (x + r, y), (x, y + r)], fc, ec, 0.58, gid)
        if shape in ("triangle", "down"):
            a = r if shape == "triangle" else -r
            return self.poly([(x - r, y + a), (x, y - a), (x + r, y + a)], fc, ec, 0.58, gid)
        require(shape in ("cross", "plus"), f"Unknown shape {shape}.")
        dx = 0 if shape == "plus" else r
        self.rule(x - r, y - dx, x + r, y + dx, c, 1, gid=gid)
        return self.rule(x - dx, y + r, x + dx, y - r, c, 1)

    def key(self, x, y, role, name=None, open=False):
        c, sym = self.s.role(role)
        text = name or self.s.term(role)
        self.dot(x + 1.3, y, self.s.min_dot, c, sym, open)
        self.text(x + 3.8, y, text, self.s.small, "left")
        return x + 4 + self.s.extent(text, self.s.small)

    def record(self, key, x, y, value, kind="point", **details):
        id = f"observation-{len(self.evidence) + 1}"
        self.evidence.append(
            {
                "svg_id": id,
                "key": str(key),
                "kind": kind,
                "x_mm": round(float(x), 5),
                "y_mm": round(float(y), 5),
                "value": value,
                **details,
            }
        )
        return id

    def axis(self, x, end, y, limits, title="", positions=None):
        convert = scale(*limits, x, end)
        self.rule(x, y, end, y, INK, 0.65)
        if positions is None:
            for n in (5, 4, 3, 2):
                vv = ticks(limits, n)
                words = tick_labels(vv)
                if all(
                    convert(b) - convert(a)
                    > (self.s.extent(u, self.s.small) + self.s.extent(v, self.s.small)) / 2 + 1.4
                    for a, b, u, v in zip(vv, vv[1:], words, words[1:])
                ):
                    break
        else:
            vv = positions
            words = tick_labels(vv)
        for v, t in zip(vv, words, strict=True):
            at = convert(v)
            self.rule(at, y, at, y + 1, INK)
            self.text(at, y + 3.45, t, self.s.small)
        if title:
            self.text((x + end) / 2, y + 8.4, title, span=end - x + 8)

    def check(self):
        with warnings.catch_warnings(record=True) as notes:
            warnings.simplefilter("always")
            self.fig.canvas.draw()
        for note in notes:
            if "Glyph" in str(note.message) and "missing" in str(note.message):
                raise ValueError(
                    f"{note.message} Choose a font with the required glyphs in the shared style."
                )
            warnings.warn(str(note.message), note.category, stacklevel=2)
        renderer = self.fig.canvas.get_renderer()
        boxes = []
        for obj in self.labels:
            text = obj.get_text()
            if not text:
                continue
            b = obj.get_window_extent(renderer)
            if (
                b.x0 < -0.2
                or b.y0 < -0.2
                or b.x1 > self.fig.bbox.width + 0.2
                or b.y1 > self.fig.bbox.height + 0.2
            ):
                raise ValueError(
                    f"Page edge cuts off {text!r}. Use a shorter label or a wider placement."
                )
            for other, area in boxes:
                if b.shrunk(0.995, 0.995).overlaps(area):
                    ix = min(area.x1, b.x1) - max(area.x0, b.x0)
                    iy = min(area.y1, b.y1) - max(area.y0, b.y0)
                    if ix > 0.6 and iy > 0.6:
                        raise ValueError(
                            f"Labels touch at final size. Separate {text!r} and {other!r}."
                        )
            boxes.append((text, b))
        for p in self.ax.patches:
            b = p.get_window_extent(renderer)
            if (
                b.x0 < -0.5
                or b.y0 < -0.5
                or b.x1 > self.fig.bbox.width + 0.5
                or b.y1 > self.fig.bbox.height + 0.5
            ):
                raise ValueError("A drawn object extends off the page. Adjust spacing or limits.")
        for line in self.ax.lines:
            if any(
                not (-0.02 <= x <= self.w + 0.02 and -0.02 <= y <= self.h + 0.02)
                for x, y in line.get_xydata()
            ):
                raise ValueError("A guide extends past the page.")
