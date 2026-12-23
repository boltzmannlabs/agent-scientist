#!/usr/bin/env python3
"""Render a data-linked plate. Omit --data for an explicitly labelled demonstration."""

import argparse
import csv
import hashlib
import importlib
import json
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from xml.etree import ElementTree as ET

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pymupdf

HERE = Path(__file__).resolve().parent
PLATES = HERE.parent / "templates" / "plates"
INPUT = PLATES / "inputs"
sys.path.insert(0, str(PLATES))
import preflight
from canvas import PROFILES, Style, allowed, label, require

FAMILIES = (
    "distribution",
    "quartet",
    "traits",
    "genome",
    "paired",
    "mechanism",
    "spatial",
    "time",
    "library",
)
DESIGNS = ("integrated", "mechanism", "evidence")


def sha(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def as_json(path, obj):
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8"
    )


def json_file(path):
    if path is None:
        return {}

    def strict(items):
        d = {}
        for key, value in items:
            require(key not in d, f"Repeated JSON key {key} in {path.name}.")
            d[key] = value
        return d

    obj = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=strict)
    require(isinstance(obj, dict), f"{path} must contain a JSON object.")
    return obj


def read_rows(path, fields, mapping=None):
    require(
        isinstance(mapping or {}, dict), "columns must map template fields to input header names."
    )
    keys = mapping or {}
    allowed(keys, fields, "columns")
    headers = [label(keys.get(name, name)) for name in fields]
    require(len(set(headers)) == len(headers), "Each field needs its own column.")
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(
            f, delimiter="\t" if path.suffix.lower() == ".tsv" else ",", strict=True
        )
        header = reader.fieldnames or []
        require(len(set(header)) == len(header), f"Repeated column names in {path.name}.")
        missing = set(headers) - set(header)
        require(
            not missing,
            f"{path.name} needs the columns {', '.join(sorted(missing))}. Use columns to map different header names.",
        )
        rows = []
        for i, r in enumerate(reader, 2):
            require(
                None not in r and all(v is not None for v in r.values()),
                f"Check the number of fields at row {i} of {path.name}.",
            )
            rows.append(
                {name: r[header].strip() for name, header in zip(fields, headers, strict=True)}
            )
    require(rows, f"No rows in {path.name}.")
    return rows


def save_rows(path, rows):
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def sample(family):
    return json_file(INPUT / (family + ".json")) if (INPUT / (family + ".json")).exists() else {}


def example_roles(family):
    """Scope the two print palettes to the bundled demonstrations."""
    if family == "distribution":
        return {}  # Group colors come from the distribution settings.
    plant_series = family in ("time", "paired", "traits")
    name = "ink_pine_teal" if plant_series else "deep_three"
    slots = (1, 3, 2) if plant_series else (1, 2, 3)
    roles = {
        role: {"palette": name, "index": slot}
        for role, slot in zip(("first", "second", "third"), slots, strict=True)
    }
    if plant_series:
        roles["plant"] = {"palette": name, "index": 2}
    return roles


def matches_example(family, mod, rows):
    """Protect copies of teaching data after CSV export, column mapping or a sort."""

    def same(candidate):
        if len(candidate) != len(rows):
            return False

        def keys(table):
            return sorted(tuple(record[k] for k in mod.FIELDS) for record in table)

        return keys(rows) == keys(candidate)

    if family == "distribution":
        return same(mod.demo())
    names = ("genome", "protein") if family == "genome" else (family,)
    return any(same(read_rows(INPUT / (name + ".csv"), mod.FIELDS)) for name in names)


def build(
    family, settings=None, *, data=None, style=None, width=None, journal="general", design=None
):
    require(family in FAMILIES, f"Choose a family from {FAMILIES}.")
    mod = importlib.import_module("timeline" if family == "time" else family)
    example = data is None
    cfg = sample(family) if example else {}
    if settings is not None:
        require(isinstance(settings, dict), "Supply a settings object.")
        cfg = {**cfg, **settings}
    allowed(cfg, ("columns", "options", "simulated", "design"), f"{family} settings")
    opts = cfg.get("options", {}).copy() if isinstance(cfg.get("options", {}), dict) else None
    allowed(opts, mod.OPTIONS, "options")
    simulated = cfg.get("simulated", example)
    require(
        type(simulated) is bool and (not example or simulated), "The example uses simulated data."
    )
    design = design or cfg.get("design", "integrated")
    require(
        design in DESIGNS and (design == "integrated" or family == "mechanism"),
        "Use --design with the mechanism family.",
    )
    if family == "mechanism":
        opts["_design"] = design
    path = INPUT / (family + ".csv") if example else Path(data)
    require(
        family != "library" or example, "Use the illustration functions to draw a custom plate."
    )
    if family == "library":
        rows = []
    elif example and family == "distribution":
        rows = mod.demo()
    else:
        rows = read_rows(path, mod.FIELDS, cfg.get("columns"))
    assets = {
        "folder": path.resolve().parent,
        "inputs": {},
        "demo": example,
        "simulated": simulated,
        "tables": {},
        "notes": [],
    }
    if path.is_file():
        assets["inputs"]["data"] = sha(path)
        if not simulated:
            require(
                not matches_example(family, mod, rows),
                "The input matches a bundled simulation. Mark it simulated in settings.",
            )
    if example and (style is None or isinstance(style, dict) and "roles" not in style):
        style = {**(style or {}), "roles": example_roles(family)}
    s = Style(journal, width, style)
    p, caption, alt = mod.render(s, rows, opts, assets)
    prefix = "Simulated example. " if simulated else ""
    if family == "library":
        prefix = "Schematic illustrations. "
    elif simulated:
        # Shorten duplicate status text without downcasing assay names, genes or units.
        def trim_status(text):
            if text.startswith("Simulated "):
                text = text.removeprefix("Simulated ")
                return text[:1].upper() + text[1:]
            return text

        caption, alt = map(trim_status, (caption, alt))
    p.check()
    return (
        p,
        rows,
        prefix + caption,
        prefix + alt,
        assets,
        {
            "family": family,
            "settings": cfg,
            "journal": journal,
            "width_mm": s.width,
            "design": design,
            "simulated": simulated,
        },
    )


def group_art(path, art, desc, mark_labels=None):
    """Preserve stacking order while assembling nested, named SVG groups."""
    ns = "http://www.w3.org/2000/svg"
    for prefix, uri in (
        ("", ns),
        ("xlink", "http://www.w3.org/1999/xlink"),
        ("dc", "http://purl.org/dc/elements/1.1/"),
        ("cc", "http://creativecommons.org/ns#"),
        ("rdf", "http://www.w3.org/1999/02/22-rdf-syntax-ns#"),
    ):
        ET.register_namespace(prefix, uri)
    tree = ET.parse(path)
    root = tree.getroot()
    description = ET.Element("{" + ns + "}desc", id="figure-description")
    description.text = desc
    root.insert(0, description)
    root.set("role", "img")
    root.set("aria-describedby", "figure-description")
    # Keep a sans-serif stack when a browser lacks the named plotting font.
    for item in root.iter("{" + ns + "}text"):
        style = item.get("style", "")
        for family in ("Arial", "DejaVu Sans", "Liberation Sans"):
            style = style.replace(f"'{family}';", f"'{family}', sans-serif;")
        if style:
            item.set("style", style)
    if mark_labels:
        by_id = {node.get("id"): node for node in root.iter() if node.get("id")}
        for key, value in mark_labels.items():
            require(key in by_id, f"No SVG object for label {key}.")
            title = ET.Element("{" + ns + "}title")
            title.text = value
            by_id[key].insert(0, title)
    axes = root.find(".//*[@id='axes_1']")
    require(axes is not None, "Expected one plotting canvas in SVG.")
    boundaries = {}
    for part in art:
        ids = [obj.get("id") for obj in axes]
        start = ids.index(boundaries.get(part["first"], part["first"]))
        end = ids.index(boundaries.get(part["last"], part["last"])) + 1
        require(start < end, "Check stack order in SVG drawing.")
        group = ET.Element("{" + ns + "}g", id=part["svg_id"])
        ET.SubElement(group, "{" + ns + "}title").text = part["component"].replace("_", " ")
        group.extend(axes[start:end])
        del axes[start:end]
        axes.insert(start, group)
        boundaries[part["first"]] = boundaries[part["last"]] = part["svg_id"]
    tree.write(path, encoding="utf-8", xml_declaration=True)
    return tree


def save(result, out):
    p, rows, caption, alt, assets, spec = result
    family = spec["family"]
    parts = caption.split(". ")
    title = (
        parts[1]
        if len(parts) > 1 and parts[0] in ("Simulated example", "Schematic illustrations")
        else parts[0]
    )
    desc = alt
    for ext in ("pdf", "svg", "png"):
        meta = {"Title": title, "Creator": "Iris"}
        if ext == "svg":
            meta.update({"Description": desc, "Date": None})
        if ext == "pdf":
            meta.update({"CreationDate": None, "Subject": desc})
        p.fig.savefig(out / f"figure.{ext}", dpi=300, metadata=meta)
    for key, text in (("caption", caption), ("alt", alt)):
        (out / f"figure.{key}.txt").write_text(text.rstrip() + "\n", encoding="utf-8")
    save_rows(out / "records.csv", rows)
    for name, content in assets.get("binary", {}).items():
        (out / name).write_bytes(content)
    for name, items in assets["tables"].items():
        save_rows(out / (name + ".csv"), items)
    as_json(out / "marks.json", p.evidence)
    tree = group_art(out / "figure.svg", p.art, desc, assets.get("mark_labels"))
    if p.art:
        as_json(out / "art.json", p.art)
    ids = [el.get("id") for el in tree.iter() if "id" in el.attrib]
    require(len(ids) == len(set(ids)), "Repeated object ID in SVG.")
    require({m["svg_id"] for m in p.evidence} <= set(ids), "Missing record link in SVG.")
    check = argparse.Namespace(
        pdf=out / "figure.pdf",
        journal=spec["journal"],
        at_width_mm=p.w,
        panels=p.panels,
        caption=out / "figure.caption.txt",
        alt=out / "figure.alt.txt",
        min_ppi=None,
        checks=None,
    )
    with pymupdf.open(out / "figure.pdf") as pdf:
        proof = preflight.inspect(pdf[0], check)
        if family == "spatial":
            from spatial import verify_pixels

            proof["pixel_checks"] = verify_pixels(pdf, tree, assets["tables"]["calibration"])
    as_json(out / "preflight.json", proof)
    digests = {f.name: sha(f) for f in sorted(out.iterdir()) if f.is_file()}
    as_json(
        out / "manifest.json",
        {
            **spec,
            "height_mm": p.h,
            "panels": p.panels,
            "style": p.s.used,
            "input_sha256": assets["inputs"],
            "files": digests,
            "review": assets["notes"]
            + [
                "Check biological landmarks, captions, permissions, author disclosures and final placement."
            ],
            "versioned_sources": {
                q.name: sha(q)
                for q in sorted(
                    [
                        Path(__file__),
                        HERE / "preflight.py",
                        HERE / "figure_checks.py",
                        PLATES / "canvas.py",
                        PLATES / "art.py",
                        PLATES / (("timeline" if family == "time" else family) + ".py"),
                        HERE.parent / "references/journal-profiles.csv",
                    ]
                )
            },
            "versions": {
                "python": sys.version.split()[0],
                **{
                    n: version(n) for n in ("numpy", "matplotlib", "pypubfigs", "pymupdf", "Pillow")
                },
            },
            "credits": "Matplotlib, Hunter (2007), doi:10.1109/MCSE.2007.55. pypubfigs, Steenwyk and Rokas (2021), doi:10.1128/MRA.00871-21. Original template development assisted by OpenAI Codex (GPT-6). Record actual study inputs, analysis, authors and AI use separately.",
        },
    )
    return proof


def transaction(out, action):
    out = Path(out)
    require(
        not out.exists() and not out.is_symlink(),
        f"Choose a new output directory. {out} already exists.",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".plot-") as tmp:
        dest = Path(tmp) / "output"
        dest.mkdir()
        result = action(dest)
        require(
            not out.exists() and not out.is_symlink(),
            f"Output directory appeared during rendering. Check {out}.",
        )
        dest.rename(out)
        return result


def render(out, family, settings=None, **kwargs):
    def run(temp):
        before = set(plt.get_fignums())
        try:
            return save(build(family, settings, **kwargs), temp)
        finally:
            for n in set(plt.get_fignums()) - before:
                plt.close(n)

    return transaction(out, run)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("family", choices=FAMILIES)
    cli.add_argument(
        "--out",
        required=True,
        type=Path,
        help="New local directory for one proof and its companions",
    )
    cli.add_argument(
        "--data", type=Path, help="CSV or TSV. Resolve associated files from this table's folder."
    )
    cli.add_argument(
        "--settings", type=Path, help="JSON with options, column mappings and simulation status"
    )
    cli.add_argument("--style", type=Path, help="Shared style JSON for the manuscript")
    cli.add_argument(
        "--width-mm", type=float, help="Final width in mm. Defaults to the widest profile size."
    )
    cli.add_argument("--journal", choices=PROFILES, default="general")
    cli.add_argument(
        "--design", choices=DESIGNS, help="Compare treatments of the mechanism figure."
    )
    args = cli.parse_args()
    try:
        report = render(
            args.out,
            args.family,
            json_file(args.settings),
            data=args.data,
            style=json_file(args.style),
            width=args.width_mm,
            journal=args.journal,
            design=args.design,
        )
    except (ValueError, RuntimeError, OSError, csv.Error, TypeError) as exc:
        cli.error(str(exc))
    print(f"Saved {args.out / 'figure.pdf'} with editable SVG, PNG, source keys and review files.")
    for note in report["fixes"] + report["review"]:
        print(note)
    return int(bool(report["fixes"]))


if __name__ == "__main__":
    sys.exit(main())
