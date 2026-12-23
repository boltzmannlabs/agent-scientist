"""A calibrated field, a literal crop and measurements linked to explicit regions."""

import hashlib
import io
from pathlib import Path

import numpy as np
from canvas import (
    INK,
    Canvas,
    finite,
    label,
    num,
    positive,
    require,
    scale,
    ticks,
    unique,
    whole,
)
from PIL import Image

FIELDS = ("id", "x_px", "y_px", "value")
OPTIONS = (
    "image",
    "pixel_size",
    "length_unit",
    "detail",
    "bar",
    "roi_side_px",
    "mode",
    "selection",
    "processing",
    "measure",
    "label",
    "unit",
    "limits",
)


def target():
    """A deterministic calibration array. No specimens or source photographs."""
    image = np.full((1500, 2400), 14.0, dtype=np.float32)
    objects = [
        (805, 570, 190),
        (1193, 565, 137),
        (1555, 565, 212),
        (880, 882, 106),
        (1215, 958, 156),
        (1583, 906, 181),
    ]
    objects += [
        (278, 240, 125),
        (490, 212, 192),
        (889, 132, 137),
        (1303, 180, 199),
        (1612, 164, 101),
        (1889, 259, 130),
        (2166, 142, 144),
        (184, 467, 210),
        (387, 659, 153),
        (2017, 541, 164),
        (2265, 875, 124),
        (182, 1086, 120),
        (378, 961, 130),
        (1974, 1001, 182),
        (374, 1362, 105),
        (665, 1282, 210),
        (1001, 1366, 163),
        (1397, 1287, 121),
        (1759, 1356, 190),
        (2121, 1257, 115),
    ]
    for x, y, amplitude in objects:
        u, v = np.ogrid[-110:111, -110:111]
        d = np.sqrt(u * u + v * v)
        image[y - 110 : y + 111, x - 110 : x + 111] += amplitude * (
            0.91 * np.exp(-((d / 52) ** 4)) + 0.08 * np.exp(-(((d - 67) / 6) ** 2))
        )
    b = io.BytesIO()
    Image.fromarray(np.rint(image).astype(np.uint8)).save(b, format="PNG")
    return b.getvalue()


def read_field(opt, assets):
    if assets["demo"]:
        content = target()
        assets["binary"] = {"target.png": content}
    else:
        name = Path(label(opt.get("image"), "relative image filename"))
        path = (assets["folder"] / name).resolve()
        require(
            not name.is_absolute() and path.is_relative_to(assets["folder"]),
            "Use a relative image path in the table folder or a subfolder.",
        )
        content = path.read_bytes()
    assets["inputs"]["image"] = hashlib.sha256(content).hexdigest()
    with Image.open(io.BytesIO(content)) as f:
        require(
            f.format in ("PNG", "TIFF")
            and f.mode == "L"
            and getattr(f, "n_frames", 1) == 1
            and f.getexif().get(274, 1) == 1
            and "transparency" not in f.info,
            "This template accepts one opaque, upright 8-bit grayscale PNG or TIFF field. Retain original acquisition files. Adapt for other formats without silently converting them.",
        )
        image = np.asarray(f).copy()
    # An exported gallery field can be recompressed or renamed and remain a simulation.
    if not assets["simulated"] and image.shape == (1500, 2400):
        with Image.open(io.BytesIO(target())) as teaching:
            require(
                not np.array_equal(image, np.asarray(teaching)),
                "The image matches the simulated calibration field. Replace the field or mark it simulated.",
            )
    return image


def vector(opt, key, n, kind):
    v = opt.get(key)
    require(isinstance(v, list) and len(v) == n, f"Supply {key} as an array of {n} values.")
    return tuple(kind(x, key) for x in v)


def prepare(rows, opt, assets):
    unique(rows, "id")
    a = read_field(opt, assets)
    H, W = a.shape
    x0, y0, x1, y1 = vector(opt, "detail", 4, whole)
    require(
        0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H and (x1 - x0 < W or y1 - y0 < H),
        "detail must be a proper crop in pixel-edge coordinates [left, top, right, bottom].",
    )
    side = whole(opt.get("roi_side_px"), "roi_side_px")
    require(side > 0 and side % 2 == 1, "Use a positive odd pixel width for a centered ROI.")
    radius = side // 2
    mode = opt.get("mode")
    require(mode in ("provided", "roi_mean"), "Choose mode provided or roi_mean.")
    records = []
    for row in rows:
        k = row["id"]
        x, y = [whole(row[q + "_px"], q + "_px") for q in ("x", "y")]
        u, v = x - radius, y - radius
        require(
            x0 <= u and u + side <= x1 and y0 <= v and v + side <= y1,
            f"ROI {k} lies outside the detail window.",
        )
        require(
            all((x, y) != (r["x_px"], r["y_px"]) for r in records), f"Duplicate ROI center at {k}."
        )
        field = a[v : v + side, u : u + side]
        if mode == "roi_mean":
            require(
                row["value"] == "",
                "Leave value blank for direct pixel means. Use mode provided for external measurements.",
            )
            value = float(field.mean())
        else:
            value = None if row["value"] in ("NA", "") else finite(row["value"], k)
        records.append(
            {
                "id": k,
                "x_px": x,
                "y_px": y,
                "left": u,
                "top": v,
                "right": u + side,
                "bottom": v + side,
                "area_px": side * side,
                "value": value,
                "saturated": int((field == 255).sum()),
                "zero": int((field == 0).sum()),
            }
        )
    assets["tables"]["regions"] = records
    if any(r["saturated"] or r["zero"] for r in records):
        assets["notes"].append(
            "The selected regions contain values at an intensity limit. Check clipping and detector saturation."
        )
    return a, records, (x0, y0, x1, y1), side


def render(s, rows, opt, assets):
    sx, sy = vector(opt, "pixel_size", 2, positive)
    require(
        min(sx, sy) > 0.0000005,
        "Choose a smaller spatial unit to report the calibration accurately.",
    )
    unit = label(opt.get("length_unit"), "length_unit")
    bars = vector(opt, "bar", 2, positive)
    selection = label(opt.get("selection"), "selection rationale")
    processing = label(opt.get("processing"), "acquisition and processing description")
    a, regions, crop, side = prepare(rows, opt, assets)
    x0, y0, x1, y1 = crop
    external = opt["mode"] == "provided"
    require(
        external or opt.get("unit", "DN") == "DN",
        "Raw grayscale means use digital numbers (DN). Use provided for other calibrated quantities.",
    )
    title, limits = s.measure(
        opt.get("measure", "brightness"),
        opt.get("label", "Measurement" if external else "Mean intensity"),
        opt.get("unit", "units" if external else "DN"),
        [r["value"] for r in regions if r["value"] is not None],
        limits=opt.get("limits"),
    )
    W = s.width
    w = (W - 7) / 2
    detail = a[y0:y1, x0:x1]
    panels = [a, detail]
    h = [w * field.shape[0] * sy / (field.shape[1] * sx) for field in panels]
    require(min(h) > 14, "Use a taller crop or a wider placement to make both images readable.")
    top = 9
    bottom = top + max(h)
    name_width = max(s.extent(r["id"], s.small, True) for r in regions)
    left = 4 + max(name_width, 8.4)
    end = (
        W
        - 4
        - max(
            s.extent(num(r["value"], 2) if r["value"] is not None else "NA", s.small)
            for r in regions
        )
    )
    require(end - left > 30, "Use shorter identifiers or a wider placement.")
    x = scale(*limits, left, end)
    start = bottom + 21
    pitch = 6.1 if s.compact else 7.1
    last = start + pitch * len(rows)
    p = Canvas(s, last + 9.2)
    pixel_records = []
    centers = []
    for j, (field, height, bar) in enumerate(zip(panels, h, bars, strict=True)):
        origin = 1.4 if j == 0 else W - 1.4 - w
        name = "Detail" if j else "Full field"
        if not j and assets["simulated"]:
            name = "Simulated field"
        p.heading(origin, 4, name, origin + w)
        scale_x = w / field.shape[1]
        scale_y = height / field.shape[0]
        ppi = 25.4 / max(scale_x, scale_y)
        require(
            ppi >= float(s.profile["photo_ppi"]) - 0.01,
            f"{name} has {ppi:.0f} ppi at placement. Use more original pixels or reduce placement width.",
        )
        p.ax.imshow(
            np.repeat(field[:, :, None], 3, axis=2),
            aspect="auto",
            interpolation="none",
            resample=False,
            origin="upper",
            extent=(origin, origin + w, top + height, top),
            zorder=p.z(),
            gid=("detail" if j else "field") + "-pixels",
        )
        length = bar / sx * scale_x
        require(
            4 <= length <= w * 0.72, f"Choose a visible horizontal bar length for {name} in {unit}."
        )
        label_bar = f"{num(bar, 6)} {unit}"
        require(num(bar, 6) != "0", "Use a smaller spatial unit for the scale bar.")
        p.rule(
            origin,
            top + height + 3.6,
            origin + length,
            top + height + 3.6,
            INK,
            1.65,
            gid=p.record(
                name, origin, top + height + 3.6, bar, "scale bar", length_mm=length, unit=unit
            ),
        )
        p.text(
            origin + length + 2, top + height + 3.6, label_bar, s.small, "left", span=w - length - 2
        )
        pixel_records.append(
            {
                "panel": name,
                "width_px": field.shape[1],
                "height_px": field.shape[0],
                "width_mm": w,
                "height_mm": height,
                "source_x_units_per_px": sx,
                "source_y_units_per_px": sy,
                "length_unit": unit,
                "bar_units": bar,
                "bar_mm": length,
                "ppi_min": ppi,
                "pixels_sha256": hashlib.sha256(field.tobytes()).hexdigest(),
            }
        )
        if not j:
            for c, stroke in [(INK, 1.55), ("white", 0.75)]:
                p.box(
                    origin + x0 * scale_x,
                    top + y0 * scale_y,
                    (x1 - x0) * scale_x,
                    (y1 - y0) * scale_y,
                    "none",
                    c,
                    stroke,
                )
        else:
            for r in regions:
                u = origin + (r["x_px"] + 0.5 - x0) * scale_x
                v = top + (r["y_px"] + 0.5 - y0) * scale_y
                centers.append((u, v, r))
            mark_regions(p, centers, origin, top, w, height, side * scale_x, side * scale_y)
    assets["tables"]["calibration"] = pixel_records
    p.heading(1.4, bottom + 12.2, title, W - 1)
    for v in ticks(limits):
        p.rule(x(v), start - 4, x(v), last - 2, "#dce0e2", 0.52)
    for i, r in enumerate(regions):
        y = start + pitch * i
        p.text(1.45, y, r["id"], s.small, "left", True)
        value = r["value"]
        if value is not None:
            gid = p.record(
                r["id"], x(value), y, value, "region value", x_px=r["x_px"], y_px=r["y_px"]
            )
            p.dot(
                x(value),
                y,
                max(2.2, s.min_dot),
                *s.identity("region value", *s.role("first")),
                gid=gid,
            )
        p.text(W - 1.4, y, "NA" if value is None else num(value, 2), s.small, "right")
    p.axis(left, end, last - 1.3, limits)
    source = (
        "externally supplied measurements"
        if external
        else "mean 8-bit digital numbers computed directly from the pixels"
    )
    assets["notes"].append(
        "Confirm calibration, image provenance, selection and comparability with the instrument records. Archive originals separately."
    )
    caption = f"{title} in {len(regions)} numbered regions. {selection} {processing} The outline in the full field defines the exact crop. Pixel pitch is {num(sx, 6)} × {num(sy, 6)} {unit} (x, y). Bars show {num(bars[0], 6)} and {num(bars[1], 6)} {unit} from left to right. Each outlined region spans {side} × {side} pixels. Values are {source}. Regions in one field share a source."
    desc = ", ".join(
        r["id"] + " " + ("NA" if r["value"] is None else num(r["value"], 2)) for r in regions
    )
    return p, caption, f"Full field and calibrated detail linked to {title}. {desc}."


def mark_regions(p, centers, left, top, w, h, sx, sy):
    s = p.s
    occupied = []
    for x, y, r in centers:
        rect = (x - sx / 2, y - sy / 2, x + sx / 2, y + sy / 2)
        require(
            all(
                d < rect[1] - 0.2 or b > rect[3] + 0.2 or a > rect[2] + 0.2 or c < rect[0] - 0.2
                for a, b, c, d in occupied
            ),
            "Overlapping outlines would obscure the regions. Choose a separate indexed map or split the fields.",
        )
        occupied.append(rect)
    for i, (x, y, r) in enumerate(centers):
        for color, stroke in [(INK, 1.5), ("white", 0.66)]:
            p.box(
                x - sx / 2,
                y - sy / 2,
                sx,
                sy,
                "none",
                color,
                stroke,
                gid=p.record(
                    r["id"], x, y, [r["left"], r["top"], r["right"], r["bottom"]], "region"
                )
                if color == "white"
                else None,
            )
        dx = s.extent(r["id"], s.small, True) / 2 + 0.65
        dy = 1.62
        for u, v in [
            (x, y - sy / 2 - dy - 0.55),
            (x, y + sy / 2 + dy + 0.55),
            (x + sx / 2 + dx + 0.55, y),
            (x - sx / 2 - dx - 0.55, y),
        ]:
            if u - dx < left or u + dx > left + w or v - dy < top or v + dy > top + h:
                continue
            if any(
                u + dx + 0.25 > a and u - dx - 0.25 < c and v + dy + 0.25 > b and v - dy - 0.25 < d
                for a, b, c, d in occupied
            ):
                continue
            occupied.append((u - dx, v - dy, u + dx, v + dy))
            p.box(u - dx, v - dy, 2 * dx, 2 * dy, "white")
            p.text(u, v, r["id"], s.small, bold=True)
            break
        else:
            raise ValueError(
                f"Cannot place the label for {r['id']} clear of its ROI. Separate the annotations or widen the detail."
            )


def verify_pixels(pdf, svg, records):
    """Check RGB values after applying the PDF placement matrix. Ignore the vector overlays."""
    import base64

    references = pdf[0].get_image_info(xrefs=True)
    images = list(svg.iter("{http://www.w3.org/2000/svg}image"))
    require(
        len(references) == len(images) == len(records) == 2, "Expected a full image and a crop."
    )
    checked = []
    for reference, element, r in zip(references, images, records, strict=True):
        width, tx, ty, height, _, _ = reference["transform"]
        require(
            tx == ty == 0
            and width > 0
            and abs(width * 25.4 / 72 - r["width_mm"]) < 0.002
            and abs(abs(height) * 25.4 / 72 - r["height_mm"]) < 0.002,
            "The image placement changed the calibration.",
        )
        embedded = pdf.extract_image(reference["xref"])["image"]
        href = element.get("{http://www.w3.org/1999/xlink}href", "")
        require(
            href.startswith("data:image/png;base64,"), "Expected an embedded, lossless SVG image."
        )
        for fmt, content in (("pdf", embedded), ("svg", base64.b64decode(href.split(",", 1)[1]))):
            with Image.open(io.BytesIO(content)) as f:
                require(f.size == (r["width_px"], r["height_px"]), "Raster dimensions changed.")
                matrix = np.asarray(f.convert("RGBA"))
                if fmt == "pdf" and height < 0:
                    matrix = matrix[::-1]
                require(
                    np.all(matrix[:, :, 3] == 255)
                    and all(
                        hashlib.sha256(matrix[:, :, i].tobytes()).hexdigest() == r["pixels_sha256"]
                        for i in range(3)
                    ),
                    f"Check {r['panel']}. The saved {fmt} did not preserve the source values.",
                )
            checked.append(
                {
                    "panel": r["panel"],
                    "format": fmt,
                    "compared_pixels": r["width_px"] * r["height_px"],
                }
            )
    return checked
