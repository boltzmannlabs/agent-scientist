"""Extract the actual plot groups from the printed proof. No second plot implementation."""

import base64
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from canvas import PT


def write(out, meta, example, proof):
    root = ET.parse(out / str(meta["width"]) / "figure.svg").getroot()
    parent = root.find(".//*[@id='axes_1']")
    parts = []
    for el in list(parent):
        tag = el.get("id", "")
        if tag.startswith("panel-"):
            parts.append([])
        if parts and not tag.startswith(("guide-", "ring-")):
            parts[-1].append(el)
    plots = []
    for elements, (left, top, *_) in zip(parts[-2:], meta["rectangles"], strict=True):
        box = " ".join(f"{mm * PT:.6f}" for mm in (left - 16, top - 16, 89, 67))
        svg = ET.Element(
            "{http://www.w3.org/2000/svg}svg",
            attrib={"viewBox": box, "class": "chart", "aria-hidden": "true"},
        )
        svg.extend(elements)
        for item in svg.iter():
            item.attrib.pop("clip-path", None)
        plots.append(ET.tostring(svg, encoding="unicode"))
    data = {
        key: meta[key]
        for key in (
            "rows",
            "axes",
            "panels",
            "sites",
            "bars",
            "groups",
            "inks",
            "selected",
            "credit",
            "muted",
            "excluded",
            "ties",
            "unresolved",
        )
    }
    data.update(
        example=example,
        pt=PT,
        palette=meta["palette"],
        proofs={
            key: {mode: v["patches"][:3] for mode, v in row["views"].items()}
            for key, row in proof["candidates"].items()
        },
    )
    # Keep CSV labels inside data. User strings enter the DOM only through textContent.
    encoded = (
        json.dumps(data, ensure_ascii=True)
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    template = Path(__file__).with_name("reader.html").read_text(encoding="utf-8")
    # Keep the viewer portable and the publication artwork independent of the app icon.
    icon = Path(__file__).resolve().parents[2] / "assets/iris-small.svg"
    uri = "data:image/svg+xml;base64," + base64.b64encode(icon.read_bytes()).decode("ascii")
    template = template.replace("@IRIS_ICON@", uri)
    (out / "index.html").write_text(
        template.replace("@PLOTS@", "".join(plots)).replace("@DATA@", encoded),
        encoding="utf-8",
    )
