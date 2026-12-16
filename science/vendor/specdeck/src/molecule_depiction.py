"""Validated display-only coordinates and bond depth marks.

The authoritative molecule, its conformers and its explicit hydrogen mapping are
never changed. Stereo is checked against the actual marks sent to the drawer.
"""
from itertools import combinations
import math
import re
import xml.etree.ElementTree as ET

from rdkit import Chem
from rdkit.Chem.Draw import rdMolDraw2D


class DepictionError(ValueError):
    code = 'invalid_depiction'


def _error(message):
    raise DepictionError('Invalid depiction: ' + message)


def _infer(mol):
    candidate = Chem.Mol(mol)
    for atom in candidate.GetAtoms():
        atom.SetChiralTag(Chem.ChiralType.CHI_UNSPECIFIED)
        if atom.HasProp('_CIPCode'): atom.ClearProp('_CIPCode')
    Chem.AssignChiralTypesFromBondDirs(candidate, replaceExistingTags=True)
    Chem.AssignStereochemistry(candidate, cleanIt=True, force=True)
    return {a.GetIdx(): a.GetProp('_CIPCode') for a in candidate.GetAtoms() if a.HasProp('_CIPCode')}


def _check_stereo(reference, actual):
    expected = {a.GetIdx(): a.GetProp('_CIPCode') for a in reference.GetAtoms() if a.HasProp('_CIPCode')}
    perceived = _infer(actual)
    if any(i not in expected for i in perceived):
        _error('bond styles introduce unspecified tetrahedral stereochemistry')
    # Keep the stored representative, including enhanced-stereo group marks.
    # Regenerating automatic wedges permits reflected layouts without changing
    # that representative or the atom labels drawn by RDKit.
    if perceived != expected:
        _error('coordinates or bond styles contradict stored tetrahedral stereochemistry')


def _check_alkenes(mol):
    conf = mol.GetConformer()
    for bond in mol.GetBonds():
        stereo = bond.GetStereo()
        if stereo not in (Chem.BondStereo.STEREOE, Chem.BondStereo.STEREOZ,
                          Chem.BondStereo.STEREOCIS, Chem.BondStereo.STEREOTRANS): continue
        first, second = [conf.GetAtomPosition(i) for i in (bond.GetBeginAtomIdx(), bond.GetEndAtomIdx())]
        left, right = [conf.GetAtomPosition(i) for i in bond.GetStereoAtoms()]
        dx, dy = second.x-first.x, second.y-first.y
        cross1 = dx*(left.y-first.y)-dy*(left.x-first.x)
        cross2 = dx*(right.y-second.y)-dy*(right.x-second.x)
        scale = (dx*dx+dy*dy)
        if abs(cross1) < scale*1e-5 or abs(cross2) < scale*1e-5:
            _error('coordinates do not resolve specified double-bond stereochemistry')
        if (cross1*cross2 < 0) != (stereo in (Chem.BondStereo.STEREOE, Chem.BondStereo.STEREOTRANS)):
            _error('coordinates contradict specified double-bond stereochemistry')


def _orient_bonds(mol, styles):
    # Bond insertion order (and thus tetrahedral neighbour order) stays intact.
    rw = Chem.RWMol()
    for atom in mol.GetAtoms(): rw.AddAtom(Chem.Atom(atom))
    for bond in mol.GetBonds():
        i, j = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        row = styles.get(bond.GetIdx())
        if row and bond.GetBondType() == Chem.BondType.SINGLE and row['from'] != mol.GetAtomWithIdx(i).GetProp('_SpecDeckID'): i, j = j, i
        rw.AddBond(i, j, bond.GetBondType())
        other = rw.GetBondWithIdx(bond.GetIdx())
        other.SetIsAromatic(bond.GetIsAromatic())
        other.SetBondDir(bond.GetBondDir())
        if bond.GetBondType() == Chem.BondType.DATIVE:
            other.SetProp('_SpecDeckAcceptor', bond.GetEndAtom().GetProp('_SpecDeckID'))
    # Stereo references may point to neighbours whose bonds were added later.
    for bond in mol.GetBonds():
        other = rw.GetBondWithIdx(bond.GetIdx())
        if bond.GetStereoAtoms():
            refs = list(bond.GetStereoAtoms())
            if other.GetBeginAtomIdx() != bond.GetBeginAtomIdx(): refs.reverse()
            other.SetStereoAtoms(*refs)
        other.SetStereo(bond.GetStereo())
    rw.SetStereoGroups([Chem.CreateStereoGroup(g.GetGroupType(), rw, [a.GetIdx() for a in g.GetAtoms()]) for g in mol.GetStereoGroups()])
    rw.AddConformer(Chem.Conformer(mol.GetConformer()))
    result = rw.GetMol()
    result.UpdatePropertyCache(strict=False)
    return result


def prepare_depiction(mol, depiction):
    """Return the prepared visible graph and explicit style rows by bond index."""
    if not isinstance(depiction, dict) or set(depiction)-{'coordinates', 'bonds'}:
        _error('expected coordinates and optional bonds')
    drawing = Chem.RemoveHs(Chem.Mol(mol))
    drawing.RemoveAllConformers()
    ids = {a.GetProp('_SpecDeckID'): a.GetIdx() for a in drawing.GetAtoms()}
    coords = depiction.get('coordinates')
    if not isinstance(coords, dict) or set(coords) != set(ids):
        _error('coordinates must contain exactly every visible atom ID; hidden hydrogen coordinates are omitted')
    for id, point in coords.items():
        if not isinstance(point, list) or len(point) != 2 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in point):
            _error(f'expected finite [x, y] coordinates for {id}')
    # Normalize arbitrary units to a stable drawing scale before geometry checks.
    low = [min(p[k] for p in coords.values()) for k in (0, 1)]
    span = max(max(p[k] for p in coords.values())-low[k] for k in (0, 1))
    if not math.isfinite(span): _error('coordinate range is too large')
    scale = span or 1
    points = {id: [(p[k]-low[k])/scale for k in (0, 1)] for id, p in coords.items()}
    for bond in drawing.GetBonds():
        a, b = [points[drawing.GetAtomWithIdx(i).GetProp('_SpecDeckID')] for i in (bond.GetBeginAtomIdx(), bond.GetEndAtomIdx())]
        if math.dist(a, b) < 1e-6: _error('coordinates collapse a bonded atom pair')
    if any(math.dist(a, b) < 1e-6 for a, b in combinations(points.values(), 2)):
        _error('coordinates overlap visible atoms')
    lengths = [math.dist(points[b.GetBeginAtom().GetProp('_SpecDeckID')], points[b.GetEndAtom().GetProp('_SpecDeckID')]) for b in drawing.GetBonds()]
    unit = sorted(lengths)[len(lengths)//2] if lengths else 1
    conf = Chem.Conformer(drawing.GetNumAtoms()); conf.Set3D(False)
    for id, i in ids.items(): conf.SetAtomPosition(i, (points[id][0]*1.5/unit, points[id][1]*1.5/unit, 0))
    drawing.AddConformer(conf)
    rows = depiction.get('bonds', [])
    if not isinstance(rows, list): _error('bonds must be an array')
    styles = {}
    unknown = {i for i, label in Chem.FindMolChiralCenters(drawing, includeUnassigned=True) if label == '?'}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'from', 'to', 'style'} or row.get('style') not in ('wedge', 'hashed'):
            _error('bond styles require from, to and wedge or hashed')
        if not isinstance(row['from'], str) or not isinstance(row['to'], str) or row['from'] not in ids or row['to'] not in ids:
            _error('bond styles must reference visible atom IDs')
        bond = drawing.GetBondBetweenAtoms(ids[row['from']], ids[row['to']])
        if bond is None or bond.GetBondType() not in (Chem.BondType.SINGLE, Chem.BondType.DATIVE):
            _error('styles require an existing single or dative bond')
        if bond.GetIdx() in styles: _error('duplicate bond style')
        if ids[row['from']] in unknown:
            _error('a wedge at an unspecified stereocentre would introduce a configuration claim')
        styles[bond.GetIdx()] = row
    _check_alkenes(drawing)
    reference = Chem.Mol(drawing)
    drawing = _orient_bonds(drawing, styles)
    for atom in drawing.GetAtoms(): atom.SetAtomMapNum(0)
    drawing = rdMolDraw2D.PrepareMolForDrawing(drawing, addChiralHs=False)
    # Clear automatic marks at an explicitly styled tetrahedral origin, then
    # validate each requested mark alone so contradictory redundant marks cannot
    # be silently ignored by RDKit's stereo perception.
    origins = {ids[row['from']] for row in styles.values() if reference.GetAtomWithIdx(ids[row['from']]).GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED}
    for bond in drawing.GetBonds():
        if bond.GetBeginAtomIdx() in origins: bond.SetBondDir(Chem.BondDir.NONE)
    for idx, row in styles.items():
        bond = drawing.GetBondWithIdx(idx)
        bond.SetBondDir(Chem.BondDir.BEGINWEDGE if row['style'] == 'wedge' else Chem.BondDir.BEGINDASH)
    for idx, row in styles.items():
        origin = ids[row['from']]
        if origin not in origins: continue
        candidate = Chem.Mol(drawing)
        for bond in candidate.GetBonds():
            if bond.GetIdx() != idx and bond.GetBeginAtomIdx() == origin: bond.SetBondDir(Chem.BondDir.NONE)
        _check_stereo(reference, candidate)
    _check_stereo(reference, drawing)
    return drawing, styles


def style_svg(svg, drawing, styles, positions):
    """Overlay explicit marks with label clipping and original dative arrows."""
    if not styles: return svg
    ns = '{http://www.w3.org/2000/svg}'
    root = ET.fromstring(svg)
    for idx, row in styles.items():
        bond = drawing.GetBondWithIdx(idx)
        paths = [e for e in list(root) if re.search(r'(^|\s)bond-'+str(idx)+r'(\s|$)', e.get('class', ''))]
        # RDKit has already clipped strokes to labels. Project those endpoints
        # onto the requested axis to reuse that exact available bond interval.
        start, end = positions[row['from']], positions[row['to']]
        dx, dy = end.x-start.x, end.y-start.y
        length = math.hypot(dx, dy); ux, uy = dx/length, dy/length
        projections = []
        for path in paths:
            for x, y in re.findall(r'(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)', path.get('d', '')):
                projections.append((float(x)-start.x)*ux+(float(y)-start.y)*uy)
        lo, hi = (max(0, min(projections)), min(length, max(projections))) if projections else (0, length)
        if hi-lo < 1: _error('bond is too short to display its requested style')
        for path in paths: root.remove(path)
        group = ET.Element(ns+'g', {'class': f'bond-{idx} atom-{bond.GetBeginAtomIdx()} atom-{bond.GetEndAtomIdx()}', 'data-depiction-style': row['style'], 'data-from': row['from'], 'data-to': row['to']})
        width = min(5.5, (hi-lo)*.14)
        def point(t, w=0): return f'{start.x+ux*t-uy*w:.3f},{start.y+uy*t+ux*w:.3f}'
        def path(d, fill='none', stroke_width='1.7'):
            ET.SubElement(group, ns+'path', {'d': d, 'fill': fill, 'stroke': '#000000', 'stroke-width': stroke_width, 'stroke-linejoin': 'round'})
        if row['style'] == 'wedge':
            path(f'M{point(lo)} L{point(hi,width)} L{point(hi,-width)} Z', '#000000', '.5')
        else:
            for k in range(1, 10):
                t=k/9; at=lo+(hi-lo)*t
                path(f'M{point(at,-width*t)} L{point(at,width*t)}', stroke_width='1.3')
        if bond.GetBondType() == Chem.BondType.DATIVE:
            # Depth is independent of structural donor→acceptor direction.
            acceptor = bond.GetProp('_SpecDeckAcceptor')
            tip = hi if acceptor == row['to'] else lo
            base = tip + (-1 if acceptor == row['to'] else 1)*min(5, (hi-lo)*.3)
            path(f'M{point(base,2.5)} L{point(tip)} L{point(base,-2.5)}', stroke_width='1.2')
        root.insert(1, group)
    ET.register_namespace('', 'http://www.w3.org/2000/svg')
    return ET.tostring(root, encoding='unicode')
