"""Make a local proof browser that contains its own PDF previews. No server."""

import base64
import io
import json
import zipfile
from pathlib import Path

import pymupdf
from figures import json_file

TITLES = {
    "quartet": "Competing trees",
    "traits": "Traits across taxa",
    "genome": "Genomic tracks",
    "paired": "Paired measurements",
    "spatial": "Calibrated image",
    "mechanism": "Mechanism and tests",
    "time": "Development over time",
    "distribution": "Distributions",
    "library": "Drawing library",
}
CONCEPTS = {
    "integrated": "Aligned states",
    "mechanism": "Mechanism first",
    "evidence": "Measurements first",
}


GUIDE = {
    "quartet": "Use one supported split per gene. Match the four taxon codes, length units and method labels to your trees.",
    "traits": "Check the parent of every node, the character order and the missing-state code. Branch lengths are schematic.",
    "genome": "Confirm the coordinate origin, interval ends, direction and matching block IDs. Keep residue and genome scales distinct.",
    "paired": "Set condition order and the independent unit. Use a descriptive estimate unless resampling units is justified.",
    "mechanism": "Replace model predictions, state names, drawing geometry, control and interpretation together. Keep hypotheses distinct from measured outcomes.",
    "spatial": "Replace the calibration field and its annotations together. Verify pixel size, crop, scale bars and region selection against the original.",
    "time": "Specify the schedule, elapsed time units and true gaps. Use stages supported by the study. Compare each trajectory with the median.",
    "distribution": "Keep one ID per observation. Set group order, quantity, units and the correct sampling unit.",
    "library": "Open the editable SVG. Match a named group to its landmarks in art.json. Redraw the subject from evidence before use.",
}


def starter(folder, m, label):
    """A portable, data-only paper project from a simulated atlas example."""
    family = m["family"]
    if m["simulated"] is not True or family not in GUIDE:
        raise ValueError("Only the demonstration gallery can supply practice inputs.")
    spec = {"family": family, "id": "fig1", "width_mm": m["width_mm"]}
    if family == "mechanism":
        spec["design"] = m["design"]
    files = {}
    if family == "library":
        files.update(
            {
                "art.json": (folder / "art.json").read_bytes(),
                "library.svg": (folder / "figure.svg").read_bytes(),
            }
        )
        use = "The drawings are schematic. Use references/drawing-components.md in the skill to edit them."
    else:
        spec.update(data="records.csv", settings="settings.json")
        # The normalized records already have canonical column names.
        settings = {"options": m["settings"].get("options", {}), "simulated": True}
        files["records.csv"] = (folder / "records.csv").read_bytes()
        files["settings.json"] = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
        if family == "spatial":
            if settings["options"]["image"] != "target.png":
                raise ValueError("Expected the bundled calibration field.")
            files["target.png"] = (folder / "target.png").read_bytes()
        use = (
            "The records are simulated. Replace the entire CSV and review settings.json before using study data. "
            "Keep IDs as text. Set simulated to false only after replacing and verifying all example observations."
        )
    project = {"title": label, "journal": m["journal"], "style": "style.json", "figures": [spec]}
    files["paper.json"] = json.dumps(project, indent=2, ensure_ascii=False) + "\n"
    # A downloaded project supplies its own CSV, so save the roles used in this proof.
    roles = {
        key: {field: spec[field] for field in ("palette", "index", "symbol")}
        for key, spec in m["style"]["roles"].items()
    }
    files["style.json"] = json.dumps({"roles": roles}, indent=2, ensure_ascii=False) + "\n"
    files["START-HERE.txt"] = f"""{label} | {m["width_mm"]:g} mm

{use}
{GUIDE[family]}

With a coding assistant
Open this folder with the Iris skill available. Try this request.

Use Iris to rebuild paper.json in a new review folder. Check the exported
figure against its sources. Explain what is schematic, what can be changed, and which
details need scientific review before I adapt it. Keep my source files unchanged.

With Python 3.12 or newer
Get the iris directory from https://github.com/JLSteenwyk/iris/tree/main/skills/iris
and place it beside paper.json. From this folder in a virtual environment run

python -m pip install -r iris/requirements.txt
python iris/scripts/paper.py build paper.json --out review
python iris/scripts/paper.py audit review --project paper.json

Open review/index.html and review/fig1/figure.pdf. Use a new output name on each run.
The gallery used {m["style"]["font"]}. Font selection follows your platform by default.
Use style.json for shared choices. See iris/references/manuscripts.md.
Check local sharing permissions before including study data in a proof or a message.

{m["credits"]}
"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, content in files.items():
            archive.writestr(zipfile.ZipInfo(name), content, compress_type=zipfile.ZIP_DEFLATED)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def all_projects(cards):
    """Offer one download for browsers that limit repeated downloads from local files."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as bundle:
        for card in cards:
            key = card["id"]
            if not key.isascii() or not key.replace("-", "").isalnum():
                raise ValueError("Use letters, numbers and hyphens for example names.")
            with zipfile.ZipFile(io.BytesIO(base64.b64decode(card["starter"]))) as project:
                for name in project.namelist():
                    path = zipfile.ZipInfo(f"{key}/{name}")
                    bundle.writestr(path, project.read(name), compress_type=zipfile.ZIP_DEFLATED)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def write(root, title, manifests, mode):
    cards = []
    for key, m in manifests.items():
        f = root / key
        with pymupdf.open(f / "figure.pdf") as doc:
            page = doc[0]
            factor = min(3.5, 2800 / max(page.rect.width, page.rect.height))
            image = base64.b64encode(
                page.get_pixmap(matrix=pymupdf.Matrix(factor, factor), alpha=False).tobytes("png")
            ).decode("ascii")
        proof = json_file(f / "preflight.json")
        marks = json.loads((f / "marks.json").read_text(encoding="utf-8"))
        alt = (f / "figure.alt.txt").read_text(encoding="utf-8").strip()
        caption = (f / "figure.caption.txt").read_text(encoding="utf-8").strip()
        label = (
            CONCEPTS[m["design"]]
            if mode == "compare" or (mode == "examples" and m["family"] == "mechanism")
            else TITLES[m["family"]]
        )
        files = list(m["files"]) + ["manifest.json"]
        # The public atlas is portable. Never embed manuscript source files in its preview.
        attachments = {}
        if mode == "examples":
            if not m["simulated"]:
                raise ValueError("The demonstration gallery expects simulation inputs.")
            for name in files:
                if Path(name).name != name or (f / name).is_symlink():
                    raise ValueError("Expected a generated file in the proof folder.")
                attachments[name] = base64.b64encode((f / name).read_bytes()).decode("ascii")
        cards.append(
            {
                "id": key,
                "label": label,
                "src": image,
                "alt": alt,
                "caption": caption,
                "sim": m["simulated"],
                "family": m["family"],
                "design": m["design"],
                "marks": marks,
                "issues": proof["fixes"],
                "notes": m["review"] + proof["review"],
                "width": m["width_mm"],
                "height": m["height_mm"],
                "style": m["style"],
                "files": files,
                "attachments": attachments,
                "starter": starter(f, m, label) if mode == "examples" else None,
                "tip": GUIDE[m["family"]] if mode == "examples" else None,
                "journal": m["journal"],
            }
        )
    payload = json.dumps(
        {
            "title": title,
            "mode": mode,
            "cards": cards,
            "collection": all_projects(cards) if mode == "examples" else None,
        },
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    )
    template = (Path(__file__).resolve().parents[1] / "assets/gallery.html").read_text(
        encoding="utf-8"
    )
    (root / "index.html").write_text(
        template.replace(
            "@DATA@",
            payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"),
        ),
        encoding="utf-8",
    )
