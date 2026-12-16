"""Draw molecules from a SpecDeck report export with SpecDeck's own depiction code from the plugin.

Usage (needs a Python with RDKit, such as SpecDeck's science runtime):
  python molecule.py EXPORT_DIR                  list the molecules: id, SMILES, title
  python molecule.py EXPORT_DIR ID [ID ...] --out figs [--bond 14.4]

Writes figs/<ID>.svg. Each drawing keeps the saved depiction (layout, stereo bonds, labels) and is sized for print
so that a bond prints at about --bond pt (default 14.4 pt, 5.1 mm); place it with natural(image(...)).
"""
import argparse, hashlib, json, math, pathlib, re, sys
from highlights import highlight_layer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[4] / 'src'))
from draw_molecules import depict  # noqa: E402
from numbering import numbering_layer  # noqa: E402

DRAWN_BOND = 30  # px: SpecDeck draws with a fixed bond length of 30 px on a 360 × 220 px canvas
PAD = 6          # px of white space kept around the drawing


def extent(svg):
    """Bounding box of every path point (bonds and the glyph outlines RDKit draws for labels)."""
    xs, ys = [], []
    for d in re.findall(r"\sd='([^']*)'", svg):
        tokens = re.findall(r'[A-Za-z]|-?\d*\.?\d+(?:e-?\d+)?', d)
        cmd, args = None, []
        for t in tokens:
            if t.isalpha():
                cmd, args = t.upper(), []
                continue
            args.append(float(t))
            n = {'M': 2, 'L': 2, 'T': 2, 'Q': 4, 'S': 4, 'C': 6, 'A': 7}.get(cmd, 2)
            if len(args) == n:
                pts = args[-2:] if cmd == 'A' else args
                xs += pts[0::2]; ys += pts[1::2]; args = []
    return min(xs), min(ys), max(xs), max(ys)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('export')
    ap.add_argument('ids', nargs='*')
    ap.add_argument('--out', default='figs')
    ap.add_argument('--bond', type=float, default=14.4, help='printed bond length in pt')
    ap.add_argument('--highlights', help='JSON file with molecule and highlights; PDF export only')
    group = ap.add_mutually_exclusive_group()
    group.add_argument('--number-atoms', action='store_true', help='number visible carbons in saved atom order')
    group.add_argument('--numbering', help='JSON file with molecule, optional labels and offsets_mm')
    a = ap.parse_args()
    highlight_config = None
    if a.highlights:
        highlight_config = json.loads(pathlib.Path(a.highlights).read_text())
        if not isinstance(highlight_config, dict) or set(highlight_config) != {'molecule', 'highlights'}:
            ap.error('Highlight file requires exactly molecule and highlights')
        mid = highlight_config['molecule']
        if not isinstance(mid, str): ap.error('molecule must be a molecule ID')
        if a.ids and a.ids != [mid]: ap.error('--highlights applies to exactly its named molecule')
        a.ids = [mid]
    numbering_config = {} if a.number_atoms else None
    if a.numbering:
        numbering_config = json.loads(pathlib.Path(a.numbering).read_text())
        if not isinstance(numbering_config, dict) or 'molecule' not in numbering_config:
            ap.error('Numbering file requires molecule')
        mid = numbering_config.pop('molecule')
        if not isinstance(mid, str): ap.error('molecule must be a molecule ID')
        if a.ids and a.ids != [mid]: ap.error('--numbering applies to exactly its named molecule')
        a.ids = [mid]
    if not math.isfinite(a.bond) or not 0 < a.bond <= 100:
        ap.error('--bond must be between 0 and 100 pt')
    if any(not re.fullmatch(r'[A-Za-z0-9_.-]+', mid) or mid in ('.', '..') for mid in a.ids):
        ap.error('Invalid molecule ID')
    report = json.loads((pathlib.Path(a.export) / 'report.json').read_text())
    molecules = report.get('molecules') or {}
    if not a.ids:
        for mid, m in molecules.items():
            print(f"{mid}\t{m.get('smiles', '')}\t{m.get('title', '')}")
        return
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    scale = a.bond / DRAWN_BOND
    for mid in a.ids:
        if mid not in molecules:
            sys.exit(f'No molecule "{mid}" in {a.export}; run without IDs to list them')
        depiction = depict(molecules[mid])
        svg = depiction['svg']
        layer, settings, bounds = highlight_layer(depiction, highlight_config['highlights']) if highlight_config else ('', [], None)
        number_layer, number_settings, number_bounds = numbering_layer(molecules[mid], depiction, numbering_config, scale) if numbering_config is not None else ('', [], None)
        # Crop to the drawing and give it a print size in pt; the drawing keeps its own coordinates.
        x0, y0, x1, y1 = extent(svg)
        for extra_bounds in (bounds, number_bounds):
            if extra_bounds:
                x0, y0, x1, y1 = min(x0, extra_bounds[0]), min(y0, extra_bounds[1]), max(x1, extra_bounds[2]), max(y1, extra_bounds[3])
        x0, y0, w, h = x0 - PAD, y0 - PAD, x1 - x0 + 2 * PAD, y1 - y0 + 2 * PAD
        svg = re.sub(r"width='[\d.]+px' height='[\d.]+px'(\s+viewBox='[^']*')?",
                     f"width='{w * scale:.2f}pt' height='{h * scale:.2f}pt' viewBox='{x0:.1f} {y0:.1f} {w:.1f} {h:.1f}'", svg, count=1)
        svg = re.sub(r"<rect style='opacity:1.0;fill:#FFFFFF[^>]*>\s*</rect>", '', svg, count=1)
        if layer:
            end = svg.index('>') + 1
            svg = svg[:end] + layer + svg[end:]
        svg = svg.replace('</svg>', number_layer + '</svg>') if number_layer else svg
        number_manifest = out / f'{mid}.numbering.json'
        if numbering_config is not None and number_manifest.is_symlink():
            sys.exit(f'Refusing to overwrite symbolic link: {number_manifest}')
        target = out / f'{mid}.svg'
        manifest = out / f'{mid}.highlights.json'
        if highlight_config and manifest.is_symlink():
            sys.exit(f'Refusing to overwrite symbolic link: {manifest}')
        if target.is_symlink():
            sys.exit(f'Refusing to overwrite symbolic link: {target}')
        target.write_text(svg)
        if highlight_config:
            manifest.write_text(json.dumps({'molecule': mid, 'molecule_sha256': hashlib.sha256(json.dumps(molecules[mid], sort_keys=True).encode()).hexdigest(), 'svg_sha256': hashlib.sha256(svg.encode()).hexdigest(), 'bond_pt': a.bond, 'highlights': settings}, indent=2) + '\n')
        if numbering_config is not None:
            number_manifest.write_text(json.dumps({'molecule': mid, 'molecule_sha256': hashlib.sha256(json.dumps(molecules[mid], sort_keys=True).encode()).hexdigest(), 'svg_sha256': hashlib.sha256(svg.encode()).hexdigest(), 'bond_pt': a.bond, 'font': 'Inter Semibold', 'color': '#0F766E', 'labels': number_settings}, indent=2) + '\n')
        print(f"{out / (mid + '.svg')}\t{w * scale * 25.4 / 72:.1f} × {h * scale * 25.4 / 72:.1f} mm")


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
