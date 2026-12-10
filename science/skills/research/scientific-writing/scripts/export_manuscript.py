"""Build local Markdown, TeX and PDF artifacts from a reviewed manuscript."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from _common import InputError, _checked_file, read_text
from audit_claims import CLAIM_MARKER_RE, EVIDENCE_MARKER_RE


ASSETS = Path(__file__).resolve().parents[1] / "assets"
MARKDOWN = "markdown-raw_tex-raw_html-raw_attribute-latex_macros"
VENUE_STYLES = {"aaai": r"aaai20\d{2}", "neurips": r"neurips_20\d{2}"}
FIGURE_PATH = re.compile(r"figures/[A-Za-z0-9][A-Za-z0-9._-]*(?i:\.(?:png|jpe?g|pdf))")
MATH_COMMANDS = frozenset(r"""
    frac dfrac tfrac sqrt cdot times div pm mp le leq ge geq neq approx sim equiv propto
    sum prod int iint oint lim liminf limsup min max log ln exp sin cos tan det argmin argmax
    in notin subset subseteq supset supseteq cup cap setminus emptyset land lor forall exists
    to mapsto rightarrow leftarrow leftrightarrow Rightarrow Leftarrow Leftrightarrow
    alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu
    xi pi varpi rho varrho sigma varsigma tau upsilon phi varphi chi psi omega
    Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega
    infty partial nabla ell hbar bot top perp parallel mid quad qquad ldots cdots vdots ddots
    mathbb mathbf mathcal mathrm mathsf mathit mathnormal boldsymbol text operatorname
    left right middle lvert rvert lVert rVert langle rangle
    hat widehat tilde widetilde bar overline underline vec dot ddot underbrace overbrace
    circ degree prime neg ast star
    % # { } _ & $ , : ; ! | \
""".split())


def invoke(command, *, cwd, data=None):
    try:
        result = subprocess.run(command, cwd=cwd, input=data, capture_output=True, timeout=180)
    except subprocess.TimeoutExpired as error:
        raise InputError(f"{Path(command[0]).name} timed out") from error
    if result.returncode:
        missing = re.search(rb"File .([A-Za-z0-9._-]+\.(?:sty|cls|fmt)). not found",
                            result.stdout + result.stderr)
        if missing:
            raise InputError(f"local TeX package file is missing: {missing[1].decode()}")
        raise InputError(f"{Path(command[0]).name} failed (exit {result.returncode}); "
                         "check the manuscript, style and installed renderer dependencies")
    return result.stdout


def executable(name, *, required=True):
    tool = shutil.which(name) or shutil.which(f"sci-{name}") or shutil.which(f"agsci-{name}")
    if tool is None and required:
        raise InputError(f"{name} is required for PDF export; see the local renderer setup guide")
    return str(Path(tool).absolute()) if tool else None


def compile_pdf(staging, target):
    tectonic = executable("tectonic", required=False) if target != "aaai" else None
    if tectonic:
        invoke([tectonic, "-X", "compile", "--untrusted", "--only-cached", "paper.tex"], cwd=staging)
        return
    pdflatex = executable("pdflatex")
    command = [pdflatex, "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "paper.tex"]
    for _ in range(2):
        invoke(command, cwd=staging)


def metadata_and_figures(document, *, review):
    original = document["meta"]
    metadata = {key: original[key] for key in ("title", "abstract", "author", "date") if key in original}
    if not metadata.get("title", {}).get("c") or not metadata.get("abstract", {}).get("c"):
        raise InputError("supply a title and abstract in the manuscript's YAML front matter")
    if not document["blocks"]:
        raise InputError("supply manuscript sections after the YAML front matter")
    if review:
        metadata.pop("author", None)
        metadata.pop("date", None)
    document["meta"] = metadata

    figures = set()
    nodes = [document["blocks"], metadata]
    while nodes:
        node = nodes.pop()
        if isinstance(node, list):
            nodes.extend(node)
        elif isinstance(node, dict):
            kind, value = node.get("t"), node.get("c")
            if kind in {"RawBlock", "RawInline"}:
                raise InputError("raw Markdown HTML and LaTeX are not supported")
            if kind == "Image":
                path = value[-1][0]
                if not FIGURE_PATH.fullmatch(path):
                    raise InputError("figures must use local figures/FILE.png, .jpg, or .pdf links")
                figures.add(path)
            if kind == "Math":
                formula = value[1]
                commands = re.findall(r"\\([A-Za-z]+|.)", formula)
                if "^^" in formula or set(commands) - MATH_COMMANDS:
                    raise InputError("an equation contains unsupported TeX commands")
                if re.search(r"(?<!\\)%", formula):
                    raise InputError("use an escaped percent sign in equations")
            nodes.extend(node.values())
    return sorted(figures)


def copy_figures(source, staging, figures):
    if not figures:
        return
    if (source / "figures").is_symlink():
        raise InputError("the figures directory must not be a symbolic link")
    total = 0
    (staging / "figures").mkdir()
    for name in figures:
        image = source / name
        if image.is_symlink() or not image.is_file():
            raise InputError(f"missing or linked figure: {name}")
        total += image.stat().st_size
        if total > 100_000_000:
            raise InputError("figures exceed the 100 MB bundle limit")
        shutil.copyfile(image, staging / name)


def venue_variables(target, mode, style_path, staging):
    if target in VENUE_STYLES:
        if style_path is None:
            raise InputError(f"{target} requires an official .sty file supplied with --style")
        if not re.fullmatch(VENUE_STYLES[target], style_path.stem):
            raise InputError("the style filename does not match the requested venue and edition")
        shutil.copyfile(_checked_file(style_path, {".sty"}), staging / style_path.name)
        options = {"aaai": "submission", "neurips": "preprint" if mode == "preprint" else ""}
        return ["-V", f"{target}=true", "-V", f"venue-style={style_path.stem}",
                "-V", f"venue-options={options[target]}"]
    if style_path is not None:
        raise InputError("--style is for an official AAAI or NeurIPS style file")
    return []


def publish(staging, output_dir, paths):
    output_dir.mkdir(mode=0o700)
    try:
        for path in paths:
            (staging / path).rename(output_dir / path)
    except BaseException:
        shutil.rmtree(output_dir)
        raise


def export(args):
    mode = args.mode or ("review" if args.target in VENUE_STYLES else "preprint")
    if ((args.target == "aaai" and mode != "review")
            or (args.target not in VENUE_STYLES and mode != "preprint")):
        raise InputError("this target does not support the selected manuscript mode")

    output_dir = args.output_dir.absolute()
    if output_dir.exists() or output_dir.is_symlink():
        raise InputError("output directory already exists; choose a new export directory")
    if not output_dir.parent.is_dir() or output_dir.parent.is_symlink():
        raise InputError("output parent must be an existing regular directory")
    output_dir = output_dir.resolve()
    source = read_text(args.manuscript, {".md"})
    for marker in (CLAIM_MARKER_RE, EVIDENCE_MARKER_RE):
        source = marker.sub("", source)
    pandoc = executable("pandoc")

    with TemporaryDirectory(prefix=".manuscript-", dir=output_dir.parent) as temporary:
        staging = Path(temporary)
        document = json.loads(invoke([pandoc, "--sandbox", "-f", MARKDOWN, "-t", "json"],
                                     cwd=staging, data=source.encode()))
        figures = metadata_and_figures(document, review=mode == "review")
        copy_figures(args.manuscript.absolute().parent, staging, figures)
        variables = venue_variables(args.target, mode, args.style, staging)
        data = json.dumps(document, ensure_ascii=False).encode()
        convert = [pandoc, "-f", "json", "--standalone"]
        invoke([*convert, "-t", "markdown", "-o", "paper.md"], cwd=staging, data=data)
        filters = ["--lua-filter", str(ASSETS / "aaai_tables.lua")] if args.target == "aaai" else []
        invoke([*convert, "-t", "latex", "--template", str(ASSETS / "paper.latex"),
                *variables, *filters, "-o", "paper.tex"], cwd=staging, data=data)
        compile_pdf(staging, args.target)
        with (staging / "paper.pdf").open("rb") as pdf:
            if pdf.read(5) != b"%PDF-":
                raise InputError("compiler did not produce a valid PDF header")
        files = ["paper.md", "paper.tex", "paper.pdf"]
        if figures:
            files.append("figures")
        style_info = None
        if args.style:
            files.append(args.style.name)
            style_info = {"file": args.style.name,
                          "sha256": hashlib.sha256((staging / args.style.name).read_bytes()).hexdigest()}
        receipt = {"target": args.target, "mode": mode, "style": style_info, "submission_ready": False,
                   "files": sorted(["export.json", "paper.md", "paper.tex", "paper.pdf", *figures,
                                    *([args.style.name] if args.style else [])])}
        (staging / "export.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        publish(staging, output_dir, [*files, "export.json"])
    return {"output_dir": str(output_dir), **receipt}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manuscript", type=Path, help="reviewed Markdown with title and abstract in YAML")
    parser.add_argument("--output-dir", type=Path, required=True, help="new directory for manuscript artifacts")
    parser.add_argument("--target", choices=["preprint", "arxiv", *VENUE_STYLES], default="preprint")
    parser.add_argument("--mode", choices=["review", "preprint"])
    parser.add_argument("--style", type=Path, help="approved .sty file from the official venue author kit")
    args = parser.parse_args()
    try:
        print(json.dumps(export(args), indent=2))
    except (InputError, OSError) as error:
        print(f"Manuscript export failed. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
