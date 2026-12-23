#!/usr/bin/env python3
"""Start a manuscript, build a proof folder or compare it to its inputs."""

import argparse
import csv
import re
import shutil
import sys
from pathlib import Path

import figures as fg
from canvas import Style, allowed, label, require

EXAMPLE_STYLE = {
    "terms": {"early": "Early", "late": "Late"},
    "roles": {
        **fg.example_roles("paired"),
        "early": {"palette": "ink_pine_teal", "index": 1, "symbol": "circle"},
        "late": {"palette": "ink_pine_teal", "index": 3, "symbol": "triangle"},
    },
    "measures": {"span": {"label": "Leaf span", "unit": "mm", "limits": [6, 24]}},
}


def start(path, families=()):
    """Every data-bearing example becomes a replaceable local table."""

    def create(root):
        names = list(dict.fromkeys(families or ["traits", "paired", "time"]))
        fg.as_json(root / "style.json", EXAMPLE_STYLE)
        records = []
        for i, name in enumerate(names, 1):
            require(name in fg.FAMILIES, f"Unknown template {name}.")
            spec = {
                "id": f"fig{i}-{name}",
                "family": name,
                "width_mm": 89 if name in ("paired", "distribution") else 183,
            }
            if name != "library":
                spec.update(data=f"{name}.csv", settings=f"{name}.json")
                if name == "spatial":
                    from spatial import target

                    (root / "target.png").write_bytes(target())
                if name == "distribution":
                    from distribution import demo

                    fg.save_rows(root / spec["data"], demo())
                else:
                    shutil.copyfile(fg.INPUT / spec["data"], root / spec["data"])
                fg.as_json(root / spec["settings"], {"simulated": True, **fg.sample(name)})
            records.append(spec)
        recipe = {
            "title": "Example figures",
            "journal": "nature",
            "style": "style.json",
            "figures": records,
        }
        fg.as_json(root / "paper.json", recipe)

    return fg.transaction(path, create)


def inside(root, name):
    name = Path(label(name, "relative filename"))
    path = (root / name).resolve()
    require(
        not name.is_absolute() and path.is_relative_to(root.resolve()) and path.is_file(),
        f"Use a local file from the project directory or a subfolder. Check {name}.",
    )
    return path


def identifier(text):
    require(
        re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,69}", label(text, "figure id"))
        and text == text.strip(),
        "Start each figure ID with a letter and use only letters, numbers, underscores and hyphens.",
    )
    return text


def read_recipe(path):
    path = Path(path).resolve()
    doc = fg.json_file(path)
    allowed(doc, ("title", "journal", "style", "figures"), "paper")
    title = label(doc.get("title", "Manuscript proofs"))
    journal = doc.get("journal", "general")
    files = {"paper": fg.sha(path)}
    style_path = inside(path.parent, doc["style"]) if "style" in doc else None
    if style_path:
        files["style"] = fg.sha(style_path)
    style = fg.json_file(style_path)
    specs = doc.get("figures")
    require(isinstance(specs, list) and specs, "Supply a list of figures.")
    jobs = {}
    for item in specs:
        allowed(item, ("id", "family", "width_mm", "data", "settings", "design"), "figure")
        key = identifier(item.get("id"))
        require(
            key.casefold() not in {k.casefold() for k in jobs},
            "Use distinct figure IDs, including on case-insensitive filesystems.",
        )
        family = item.get("family")
        require(family in fg.FAMILIES, f"Choose the family for {key} from {fg.FAMILIES}.")
        require(
            (family == "library") == ("data" not in item),
            f"{key} needs its own data table unless it is the drawing library.",
        )
        paths = {k: inside(path.parent, item[k]) for k in ("data", "settings") if k in item}
        for role, source in paths.items():
            files[f"{key}/{role}"] = fg.sha(source)
        settings = fg.json_file(paths.get("settings"))
        if family == "spatial":
            options = settings.get("options", {})
            from spatial import OPTIONS

            allowed(options, OPTIONS, "spatial options")
            image = inside(paths["data"].parent, options.get("image"))
            files[f"{key}/image"] = fg.sha(image)
        width = Style(journal, item.get("width_mm"), style).width
        jobs[key] = {
            "family": family,
            "data": paths.get("data"),
            "settings": settings,
            "design": item.get("design"),
            "style": style,
            "journal": journal,
            "width": width,
        }
    return title, jobs, files


def consistency(manifests):
    """Compare effective choices. A shared spelling with different units is an error."""
    registry = {}
    users = {}

    def register(k, value, figure):
        require(
            k not in registry or registry[k] == value,
            f"{k} conflicts across {', '.join(users.get(k, []) + [figure])}. Check labels, units, encodings and limits in the shared style. Assign separate measurement keys to genuinely different quantities.",
        )
        registry[k] = value
        users.setdefault(k, []).append(figure)

    for key, m in manifests.items():
        s = m["style"]
        for name in ("case", "font", "body_pt"):
            register(name, s[name], key)
        register("journal", m["journal"], key)
        for group in ("roles", "terms", "measures", "identities"):
            for name, item in s[group].items():
                if group == "measures":
                    item = {k: v for k, v in item.items() if k != "shared"}
                register(f"{group}/{name}", item, key)
        for file, digest in m["versioned_sources"].items():
            register(f"source/{file}", digest, key)
        for package, v in m["versions"].items():
            register(f"version/{package}", v, key)
        require(m["panels"] == getattr(m["panels"], s["case"])(), f"Panel case differs for {key}.")
        require(
            m["panels"].lower() == "abcdefghijklmnopqrstuvwxyz"[: len(m["panels"])],
            f"Check panel order in {key}.",
        )
    return {name: {"figures": users[name], "value": v} for name, v in registry.items()}


def lock(folder, title, files, keys, mode="paper"):
    manifests = {name: fg.json_file(folder / name / "manifest.json") for name in keys}
    shared = consistency(manifests)
    from gallery import write

    write(folder, title, manifests, mode)
    bundle = {
        "format": 1,
        "title": title,
        "mode": mode,
        "project_sha256": files,
        "shared": shared,
        "figures": {name: fg.sha(folder / name / "manifest.json") for name in manifests},
        "index_sha256": fg.sha(folder / "index.html"),
    }
    fg.as_json(folder / "paper-lock.json", bundle)


def audit(folder, project=None):
    root = Path(folder)
    saved = fg.json_file(root / "paper-lock.json")
    require(saved.get("format") == 1, "Unsupported paper manifest.")
    require(
        fg.sha(root / "index.html") == saved["index_sha256"],
        "The gallery was modified. Regenerate it from the project.",
    )
    if project is not None:
        _, jobs, files = read_recipe(project)
        require(
            files == saved["project_sha256"] and list(jobs) == list(saved["figures"]),
            "Paper source, data, calibration image, settings or style changed since the build. Rebuild in a new directory.",
        )
    manifests = {}
    fixes = []
    for key, digest in saved["figures"].items():
        base = root / identifier(key)
        manifest = inside(base, "manifest.json")
        require(fg.sha(manifest) == digest, f"{key} manifest was modified.")
        m = fg.json_file(manifest)
        manifests[key] = m
        for name, expected in m["files"].items():
            require(fg.sha(inside(base, name)) == expected, f"{key}/{name} has changed.")
        for name, value in m["input_sha256"].items():
            if saved["mode"] == "paper":
                require(
                    saved["project_sha256"].get(f"{key}/{name}") == value,
                    f"{key}/{name} changed during rendering. Rebuild from a stable copy.",
                )
        report = fg.json_file(base / "preflight.json")
        fixes.extend(f"{key} — {fix}" for fix in report["fixes"])
    require(
        consistency(manifests) == saved["shared"],
        "Manuscript registry changed. Check against the saved figures.",
    )
    return fixes


def build(recipe, out):
    title, jobs, files = read_recipe(recipe)

    def create(folder):
        for name, job in jobs.items():
            try:
                fg.render(folder / name, **job)
            except ValueError as exc:
                raise ValueError(f"{name} — {exc}") from exc
        lock(folder, title, files, jobs)
        return audit(folder, recipe)

    return fg.transaction(out, create)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    verbs = cli.add_subparsers(dest="action", required=True)
    init = verbs.add_parser("init", help="Copy editable example tables into a new folder")
    init.add_argument("directory", type=Path)
    init.add_argument(
        "--family",
        action="append",
        choices=fg.FAMILIES,
        help="Repeat to choose starters. Defaults to traits, paired and time.",
    )
    make = verbs.add_parser("build", help="Render all figures and check for disagreements")
    make.add_argument("project", type=Path)
    make.add_argument("--out", required=True, type=Path)
    verify = verbs.add_parser("audit", help="Compare saved figures, optionally with their inputs")
    verify.add_argument("directory", type=Path)
    verify.add_argument("--project", type=Path)
    a = cli.parse_args()
    try:
        if a.action == "init":
            start(a.directory, a.family)
            print(
                f"Editable example files in {a.directory}. Run paper.py build {a.directory / 'paper.json'} --out proofs"
            )
            return 0
        if a.action == "build":
            issues = build(a.project, a.out)
            print(f"Open {a.out / 'index.html'} for proofs and manual checks.")
        else:
            issues = audit(a.directory, a.project)
            print(
                "Verified saved files and shared settings."
                + (" Compared source inputs." if a.project else " Source inputs were not compared.")
            )
    except (OSError, KeyError, TypeError, ValueError, RuntimeError, csv.Error) as exc:
        cli.error(str(exc))
    for issue in issues:
        print(issue)
    return int(bool(issues))


if __name__ == "__main__":
    sys.exit(main())
