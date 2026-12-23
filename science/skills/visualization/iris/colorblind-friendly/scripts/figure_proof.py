"""Render an existing figure and an optional revision for visual accessibility review."""

import argparse
import hashlib
import html
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pymupdf as pdf

from color_metrics import VIEWS, require, views


def render(source, folder, prefix, page_number, width_mm, dpi):
    require(source.suffix.lower() in {".pdf", ".svg", ".jpg", ".jpeg", ".png", ".tif", ".tiff"},
            "Use a PDF, SVG, PNG, JPEG or TIFF.")
    with pdf.open(source) as document:
        require(1 <= page_number <= len(document), "Choose a valid page number, starting at 1.")
        page = document[page_number - 1]
        # Use the same physical width for both versions. Do not distort aspect ratios.
        scale = width_mm / 25.4 * dpi / page.rect.width
        require(page.rect.height * page.rect.width * scale**2 <= 20_000_000,
                "Reduce the proof width or DPI to stay below 20 megapixels.")
        pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csRGB, alpha=False)
        original = np.frombuffer(pix.samples, np.uint8).reshape(-1, 3)
        # Work in strips to avoid allocating five full-size floating point images.
        results = {mode: np.empty_like(original) for mode in VIEWS[1:]}
        for start in range(0, len(original), 65536):
            region = slice(start, start + 65536)
            for mode, pixels in views(original[region] / 255.0):
                if mode != "original":
                    results[mode][region] = np.rint(pixels * 255).astype(np.uint8)
        for mode, data in {"original": original, **results}.items():
            image = pdf.Pixmap(pdf.csRGB, pix.width, pix.height, data.tobytes(), False)
            image.set_dpi(dpi, dpi)
            image.save(folder / f"{prefix}-{mode}.png")
    return {
        "source": source.name,
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "page": page_number,
        "pixels": [pix.width, pix.height],
    }


def build(source, out, *, after=None, page=1, width_mm=89, dpi=240, task=None):
    require(math.isfinite(width_mm) and width_mm > 0 and dpi > 0, "Use positive width and DPI.")
    require(not out.exists() and not out.is_symlink(), "Use a new output directory.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp:
        folder = Path(temp) / "review"
        folder.mkdir()
        inputs = {"before": source}
        if after is not None:
            inputs["after"] = after
        report = {
            "width_mm": width_mm,
            "dpi": dpi,
            "background": "white",
            "views": VIEWS,
            "severity": 100,
            "inputs": {
                key: render(path, folder, key, page, width_mm, dpi)
                for key, path in inputs.items()
            },
            "review": "Inspect the figure manually. Simulations do not certify accessibility.",
        }
        (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        template = Path(__file__).with_name("review.html").read_text(encoding="utf-8")
        review = template.replace("@LAYOUT@", "paired" if after else "single")
        review = review.replace("@WIDTH@", f"{width_mm:g}")
        instruction = task or "Trace a group from its key to the smallest mark. Check crossings, labels and boundaries in each view."
        (folder / "index.html").write_text(review.replace("@TASK@", html.escape(instruction)), encoding="utf-8")
        folder.rename(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--after", type=Path, help="Optional revised figure")
    parser.add_argument("--task", help="A specific reading task to show in the review")
    parser.add_argument("--page", type=int, default=1, help="One-based page in each input")
    parser.add_argument("--width-mm", type=float, default=89)
    parser.add_argument("--dpi", type=int, default=240)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        build(**vars(args))
    except (ValueError, OSError, RuntimeError, pdf.FileDataError) as exc:
        parser.error(str(exc))
    print("Review", args.out / "index.html")
