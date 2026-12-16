"""PDF-only atom labels: RDKit placement, bundled Inter Semibold, optional print-space offsets."""
import math
import pathlib
import re
import unicodedata
from functools import lru_cache
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from xml.sax.saxutils import quoteattr
from xml.etree import ElementTree
from fontTools.pens.boundsPen import BoundsPen
from fontTools.svgLib.path import parse_path
from rdkit import Chem
from rdkit.Chem.Draw import rdMolDraw2D
from rdkit.Geometry import Point2D
from molecule_model import inspect_record

FONT = pathlib.Path(__file__).resolve().parents[2] / 'assets/fonts/Inter-SemiBold.otf'
COLOUR = '#0F766E'
LABEL_SIZE = 13.5  # drawing px; 6.48 pt at the default print scale
# Restore RDKit's usual 1.5-unit bond length from SpecDeck's 30-pixel bonds.
PIXELS_PER_UNIT = 20


@lru_cache(maxsize=1)
def label_font():
    if not FONT.is_file():
        raise ValueError('Bundled Inter Semibold font is missing')
    return TTFont(FONT)


def placement_text(label, font):
    # RDKit's note parser does not reliably handle UTF-8. Use same-width ASCII
    # stand-ins for placement only; the final paths come from the real Unicode glyphs.
    cmap, metrics = font.getBestCmap(), font['hmtx'].metrics
    candidates = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-'
    return ''.join(c if c.isascii() else min(candidates, key=lambda a: abs(metrics[cmap[ord(a)]][0] - metrics[cmap[ord(c)]][0])) for c in label)


def unicode_paths(label, box, font):
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    size = LABEL_SIZE / font['head'].unitsPerEm
    pen = SVGPathPen(glyphs); bounds = BoundsPen(glyphs); advance = 0
    for char in label:
        name = cmap[ord(char)]; glyph = glyphs[name]
        transform = (size, 0, 0, -size, advance * size, 0)
        glyph.draw(TransformPen(pen, transform)); glyph.draw(TransformPen(bounds, transform))
        advance += font['hmtx'].metrics[name][0]
    x0, y0, x1, y1 = bounds.bounds
    dx, dy = (box[0]+box[2]-x0-x1)/2, (box[1]+box[3]-y0-y1)/2
    shifted = SVGPathPen(None)
    parse_path(pen.getCommands(), TransformPen(shifted, (1,0,0,1,dx,dy)))
    return [shifted.getCommands()]


def drawing_text_bounds(svg):
    """Actual glyph bounds, including stereo notes, from the saved depiction."""
    boxes = []
    for element in ElementTree.fromstring(svg).iter():
        classes = element.get('class', '').split()
        if element.tag.endswith('path') and any(c in ('note', 'CIP_Code') or c.startswith('atom-') for c in classes) and not any(c.startswith('bond-') for c in classes):
            pen = BoundsPen(None)
            parse_path(element.get('d', ''), pen)
            if pen.bounds: boxes.append(pen.bounds)
    return boxes

def avoid_text(box, obstacles):
    def blocked(dx, dy):
        return any(box[2]+dx+2>b[0] and box[0]+dx-2<b[2] and box[3]+dy+2>b[1] and box[1]+dy-2<b[3] for b in obstacles)
    if not blocked(0,0): return (0,0)
    for radius in (6, 12, 18, 24):
        for dx,dy in ((0,-radius),(radius,0),(-radius,0),(0,radius),(radius,-radius),(-radius,-radius),(radius,radius),(-radius,radius)):
            if not blocked(dx,dy): return (dx,dy)
    return (0,0)

def numbering_layer(record, depiction, config, scale):
    """Return label SVG, resolved labels, and bounds; never alter the original depiction."""
    if not isinstance(config, dict) or set(config) - {'labels', 'offsets_mm'}:
        raise ValueError('Numbering accepts only labels and offsets_mm')
    atoms = {a['id']: a for a in depiction['atoms']}
    labels = config.get('labels')
    if 'labels' not in config:
        labels = {a['id']: str(i + 1) for i, a in enumerate(a for a in depiction['atoms'] if a['visible'] and a['element'] == 'C')}
    if not isinstance(labels, dict) or len(labels) > 1000:
        raise ValueError('labels must map at most 1000 atom IDs to labels')
    offsets = config.get('offsets_mm', {})
    if not isinstance(offsets, dict) or set(offsets) - set(labels):
        raise ValueError('offsets_mm must refer to labelled atom IDs')
    font = label_font()
    cmap = font.getBestCmap()
    for aid, label in labels.items():
        if aid not in atoms or not atoms[aid]['visible']:
            raise ValueError(f'Numbering atom {aid!r} is unknown or hidden')
        if not isinstance(label, str) or not 1 <= len(label) <= 12 or any(not (c.isalnum() or c in "'-′″‴⁗/()+−±") for c in label):
            raise ValueError(f'Label for {aid!r} must be 1–12 letters, numbers or chemical label punctuation')
        if unicodedata.normalize('NFC', label) != label or any(ord(c) not in cmap for c in label):
            raise ValueError(f'Label for {aid!r} contains characters unsupported by bundled Inter Semibold')
        offset = offsets.get(aid, [0, 0])
        if not isinstance(offset, list) or len(offset) != 2 or any(type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 20 for v in offset):
            raise ValueError(f'Offset for {aid!r} must be two finite millimetre values between -20 and 20')
    if not labels:
        return '', [], None
    if not FONT.is_file():
        raise ValueError('Bundled Inter Semibold font is missing')
    mol, _ = inspect_record(record, validate_depiction=False)
    # Use the already-rendered coordinates, including custom depictions. This second drawing
    # supplies only annotation paths; its bonds and atom symbols are discarded.
    rw = Chem.RWMol(mol)
    for atom in reversed(list(rw.GetAtoms())):
        if not atoms[atom.GetProp('_SpecDeckID')]['visible']:
            rw.RemoveAtom(atom.GetIdx())
    drawing = rw.GetMol()
    conf = Chem.Conformer(drawing.GetNumAtoms())
    ordered = []
    for atom in drawing.GetAtoms():
        aid = atom.GetProp('_SpecDeckID'); point = atoms[aid]
        atom.SetAtomMapNum(0)
        conf.SetAtomPosition(atom.GetIdx(), (point['x'] / PIXELS_PER_UNIT, (depiction['height'] - point['y']) / PIXELS_PER_UNIT, 0))
        if aid in labels:
            atom.SetProp('atomNote', placement_text(labels[aid], font)); ordered.append(aid)
    drawing.RemoveAllConformers(); drawing.AddConformer(conf)
    width, height = depiction['width'], depiction['height']
    drawer = rdMolDraw2D.MolDraw2DSVG(width, height)
    opts = drawer.drawOptions()
    opts.padding = 0; opts.prepareMolsBeforeDrawing = False
    opts.fixedFontSize = 12; opts.annotationFontScale = LABEL_SIZE / 12
    opts.fontFile = str(FONT); opts.addStereoAnnotation = False
    opts.setAtomNoteColour((15/255, 118/255, 110/255))
    drawer.SetScale(width, height, Point2D(0, 0), Point2D(width / PIXELS_PER_UNIT, height / PIXELS_PER_UNIT))
    drawer.DrawMolecule(drawing); drawer.FinishDrawing()
    paths = re.findall(r"<path class='note' d='([^']*)'[^>]*/>", drawer.GetDrawingText())
    if len(paths) != sum(len(labels[aid]) for aid in ordered):
        raise ValueError('Could not associate rendered label glyphs with atom IDs')
    layer, resolved, boxes, cursor = [], [], [], 0
    obstacles = drawing_text_bounds(depiction['svg'])
    automatic_boxes = []
    for aid in ordered:
        label = labels[aid]; glyphs = paths[cursor:cursor + len(label)]; cursor += len(label)
        dx, dy = offsets.get(aid, [0, 0]); dx *= 72 / 25.4 / scale; dy *= 72 / 25.4 / scale
        if not label.isascii():
            pen = BoundsPen(None)
            for path in glyphs: parse_path(path, pen)
            glyphs = unicode_paths(label, pen.bounds, font)
        bounds = []
        for path in glyphs:
            pen = BoundsPen(None); parse_path(path, pen)
            if pen.bounds: bounds.append(pen.bounds)
        raw_box = [min(b[0] for b in bounds), min(b[1] for b in bounds),
                   max(b[2] for b in bounds), max(b[3] for b in bounds)]
        auto_dx, auto_dy = avoid_text(raw_box, obstacles + automatic_boxes)
        automatic_boxes.append([raw_box[0]+auto_dx,raw_box[1]+auto_dy,raw_box[2]+auto_dx,raw_box[3]+auto_dy])
        dx += auto_dx; dy += auto_dy
        box = [raw_box[0]+dx, raw_box[1]+dy, raw_box[2]+dx, raw_box[3]+dy]
        boxes.append(box)
        layer.append(f'<g data-atom-label={quoteattr(aid)} transform="translate({dx:.6f} {dy:.6f})" fill="{COLOUR}">' +
                     ''.join(f"<path d='{path}'/>" for path in glyphs) + '</g>')
        resolved.append({'atom_id': aid, 'label': label, 'offset_mm': offsets.get(aid, [0, 0]), 'bounds_px': box})
    return ''.join(layer), resolved, [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]
