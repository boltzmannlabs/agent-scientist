"""Pose scene pack: the docked ligand drawn inside its pocket in 3D, the way a paper's figure reads.

One Mol* structure layer draws the whole complex: the receptor as a cartoon, the ligand as
ball-and-stick, water and ions out of the picture. The camera opens on the pocket (a named focus
on the ligand's centre). A transparent full-frame overlay projects the contacts through the live
Mol* camera and draws a line from the ligand to each residue it touches, with the residue's label;
the residue itself is recoloured in Mol* on the same word through a palette cue, so the lit side
chains and the drawn lines light together.

Storyboard schema
-----------------
Shot dict for ``pose``::

    {"kind": "pose",
     "complex": "1m17.pdb",                        # PDB/mmCIF holding the receptor and the pose,
                                                   # relative to the storyboard or absolute
     "ligand": {"label": "erlotinib",              # at most three words, said as written
                "chain": "A",                      # the auth chain the ligand sits in
                "residue": "AQ4"},                 # the ligand's residue name, or a SMILES that
                                                   # RDKit matches against one residue in the chain
     "contacts": [{"name": "MET769", "chain": "A", "claim": "contact_met769"}, ...],
     "focus": "ligand",                            # optional: which named focus the camera slides to
     "note": "crystal contacts within 4 A"}        # optional on-screen footnote

``name`` is a residue name and number ("MET769"); ``chain`` its auth chain. Every contact takes its
place on screen from a claim in the ledger: the claim must exist and its ``label`` or ``value``
must name the residue ("MET769.A"), so nothing is drawn that the result does not state. The claim
should point at a contacts file derived from the coordinates. A contact whose nearest atom lies
farther than ``within`` angstrom from the ligand (default 6) is rejected, so a typo'd residue
number cannot pass. Labels on screen come from the claims ledger like in ``interaction_map``;
no distance or count is printed that the ledger does not carry.

``camera`` keys are ``[seconds, {"angle", "zoom", "slide"}]`` pairs, degrees for ``angle``, a
fraction of the shot when the time is 1 or less. ``slide`` 1 puts the camera target on the named
focus (the ligand's centre by default), so the shot opens inside the pocket. The first and last
key must differ, as in every structure shot.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

KINDS = ('pose',)
WORD = re.compile(r"[\w’'-]+", re.UNICODE)
RESIDUE = re.compile(r'[A-Z][A-Z0-9]{2}\d+$')
CHAIN = re.compile(r'[A-Za-z0-9]$')
COORDINATES = {'.pdb', '.ent', '.cif', '.mmcif'}
WATERS = {'HOH', 'DOD', 'WAT'}
MAX_CONTACTS = 8          # past eight labels the pocket stops being legible
WITHIN = 6.0              # angstrom: a named contact must be at least this close to the ligand
LEAD_IN = 0.45            # seconds a contact line takes to sweep out
# the receptor's cartoon, and the colour a touched residue turns when its word is spoken
RECEPTOR = (0.40, 0.48, 0.61)
ACCENT = (0.886, 0.758, 0.525)

_GEOMETRY: dict[str, dict] = {}


# ------------------------------------------------------------------ the file

def _complex_path(shot, claims, folder=None) -> Path | None:
    """The complex file: absolute, or relative to the film folder (where the storyboard lies)."""
    name = str(shot.get('complex') or '')
    if not name:
        return None
    path = Path(name).expanduser()
    if path.is_file():
        return path
    if folder is not None and not path.is_absolute() and (Path(folder) / path).is_file():
        return Path(folder) / path
    for claim in claims.values():               # a claim source in the film folder pins that folder
        source = str(claim.get('source_file') or '')
        if source and not Path(source).is_absolute():
            continue
        parent = Path(source).parent
        if parent.is_dir() and (parent / name).is_file():
            return parent / name
    return path if path.exists() else None


def _model(path: Path):
    import gemmi
    try:
        structure = gemmi.read_structure(str(path))
    except (ValueError, OSError, RuntimeError) as error:
        raise ValueError(f'the complex file {path.name} could not be read: {str(error)[:120]}') from None
    if len(structure) == 0 or len(structure[0]) == 0:
        raise ValueError(f'the complex file {path.name} holds no residues')
    return structure[0]


def _residue_iter(model):
    """Every non-water residue as (auth chain name, residue)."""
    for chain in model:
        for residue in chain:
            if residue.name.strip().upper() in WATERS:
                continue
            yield chain.name, residue


def _ligand_residue(model, chain_name: str, residue_spec: str, tag: str, add):
    """The ligand residue: named by comp id, or matched by SMILES through RDKit."""
    chain = next((c for c in model if c.name == chain_name), None)
    if chain is None:
        add(f'{tag}: the ligand chain {chain_name!r} is not in the complex')
        return None
    import chem
    smiles = None
    residue_name = str(residue_spec or '').strip()
    if not re.fullmatch(r'[A-Za-z0-9]{1,5}', residue_name):
        try:
            smiles = chem.parse(residue_name)
        except ValueError as error:
            add(f'{tag}: the ligand residue {residue_name!r} is neither a residue name nor a SMILES the '
                f'gate can read: {error}')
            return None
    candidates = [residue for residue in chain
                  if residue.het_flag == 'H' and residue.name.strip().upper() not in WATERS and len(residue) > 1]
    if smiles is not None:
        want = _canonical(smiles)
        for residue in candidates:
            got = _residue_smiles(residue, chain_name)
            if got is not None and got == want:
                return residue
        add(f'{tag}: no residue in chain {chain_name!r} matches the ligand SMILES; '
            'name the residue instead ("residue": "AQ4") or check the chain')
        return None
    residue = next((r for r in candidates if r.name.strip().upper() == residue_name.upper()), None)
    if residue is None:
        named = ', '.join(sorted({r.name.strip().upper() for r in candidates})) or 'none'
        add(f'{tag}: the ligand residue {residue_name!r} is not in chain {chain_name!r} '
            f'(hetero residues there: {named})')
    return residue


def _canonical(mol) -> str:
    from rdkit import Chem
    return Chem.MolToSmiles(Chem.RemoveHs(Chem.Mol(mol)))


def _residue_smiles(residue, chain_name: str) -> str | None:
    """Canonical SMILES of one residue, with bonds perceived from the coordinates."""
    from rdkit import Chem
    lines = []
    for index, atom in enumerate(residue, 1):
        pos = atom.pos
        lines.append(f'HETATM{index:5d} {atom.name:<4s}{"LIG":>3s} {chain_name[-1]:>1s}{residue.seqid.num % 10000:4d}    '
                     f'{pos.x:8.3f}{pos.y:8.3f}{pos.z:8.3f}  1.00  0.00          {atom.element.name:>2s}')
    block = '\n'.join(lines) + '\nEND\n'
    try:
        mol = Chem.MolFromPDBBlock(block, sanitize=True, proximityBonding=True)
    except Exception:                     # a residue RDKit cannot bond keeps the gate to the residue name
        return None
    if mol is None or mol.GetNumAtoms() == 0:
        return None
    try:
        return Chem.MolToSmiles(Chem.RemoveHs(mol))
    except Exception:
        return None


def _find_contact(model, name: str, chain_name: str):
    wanted = re.fullmatch(r'([A-Za-z0-9]{1,4}?)(\d+)', name)
    if not wanted:
        return None
    residue_name, seq = wanted.group(1).upper(), int(wanted.group(2))
    for chain, residue in _residue_iter(model):
        if chain == chain_name and residue.name.strip().upper() == residue_name and residue.seqid.num == seq:
            return residue
    return None


def _distance(p, q) -> float:
    return math.dist((p.x, p.y, p.z), (q.x, q.y, q.z))


def geometry(path: Path, ligand, contacts: list[dict]) -> dict:
    """What the shot draws from the coordinates: centroids and, per contact, the closest atom pair."""
    import json
    key = json.dumps([str(path), [ligand.name, ligand.seqid.num, ligand.het_flag], sorted(
        (c['name'], c['chain']) for c in contacts)], sort_keys=True)
    if key in _GEOMETRY:
        return _GEOMETRY[key]
    ligand_atoms = [atom for atom in ligand if atom.element.name != 'H']
    if not ligand_atoms:
        raise ValueError(f'the ligand residue {ligand.name} has no heavy atoms in the file')
    centre = [sum(a.pos[i] for a in ligand_atoms) / len(ligand_atoms) for i in range(3)]
    ca_points = [atom.pos for _, residue in _residue_iter(path_model(path)) for atom in residue
                 if atom.name.strip() == 'CA']
    view_centre = ([sum(p[i] for p in ca_points) / len(ca_points) for i in range(3)] if ca_points else centre)
    found = []
    for contact in contacts:
        residue = _find_contact(path_model(path), contact['name'], contact['chain'])
        if residue is None:
            raise ValueError(f'contact {contact["name"]}.{contact["chain"]} is not in the complex')
        atoms = [atom for atom in residue if atom.element.name != 'H'] or list(residue)
        best = None
        for atom in atoms:
            for ligand_atom in ligand_atoms:
                distance = _distance(atom.pos, ligand_atom.pos)
                if best is None or distance < best[0]:
                    best = (distance, atom, ligand_atom)
        found.append({'ident': f'{contact["name"]}.{contact["chain"]}', 'distance': round(best[0], 3),
                      'to': [round(v, 3) for v in (best[1].pos.x, best[1].pos.y, best[1].pos.z)],
                      'from': [round(v, 3) for v in (best[2].pos.x, best[2].pos.y, best[2].pos.z)]})
    pocket = [sum(c['to'][i] for c in found) / len(found) for i in range(3)] if found else centre
    result = {'centre': [round(v, 3) for v in view_centre], 'ligand': [round(v, 3) for v in centre],
              'pocket': [round(v, 3) for v in pocket], 'contacts': found,
              'chains': sorted({chain for chain, _ in _residue_iter(path_model(path))})}
    _GEOMETRY[key] = result
    return result


_MODEL_CACHE: dict[str, object] = {}


def path_model(path: Path):
    """The parsed model, cached per file for the gate and the timeline together."""
    if str(path) not in _MODEL_CACHE:
        _MODEL_CACHE[str(path)] = _model(path)
    return _MODEL_CACHE[str(path)]


# ---------------------------------------------------------------------- gate

def check(shot, tag, add, storyboard, claims, folder=None):
    if not shot.get('complex'):
        add(f'{tag}: a pose shot needs "complex", the file holding the receptor and the ligand')
        return
    path = _complex_path(shot, claims, folder)
    if path is None or not path.is_file():
        add(f'{tag}: complex file not found: {shot.get("complex")!r} '
            '(a path relative to the storyboard, or absolute)')
        return
    if path.suffix.lower() not in COORDINATES:
        add(f'{tag}: complex {path.name!r} is not a coordinate file (want {sorted(COORDINATES)})')
        return
    try:
        model = path_model(path)
    except ValueError as error:
        add(f'{tag}: {error}')
        return
    ligand_def = shot.get('ligand') or {}
    label = str(ligand_def.get('label') or '').strip()
    if not label:
        add(f'{tag}: the ligand needs a label')
    elif len(WORD.findall(label)) > 3:
        add(f'{tag}: the ligand label "{label}" is longer than three words')
    chain_name = str(ligand_def.get('chain') or '')
    if not CHAIN.fullmatch(chain_name):
        add(f'{tag}: the ligand chain {chain_name!r} is one letter or number')
    residue_spec = str(ligand_def.get('residue') or '')
    if not residue_spec:
        add(f'{tag}: the ligand needs "residue": its name in the file, or a SMILES to match')
    ligand = None
    if chain_name and residue_spec:
        try:
            ligand = _ligand_residue(model, chain_name, residue_spec, tag, add)
        except ValueError as error:                    # RDKit missing: a named residue still works
            add(f'{tag}: {error}')
    if re.search(r'[(=\[#@]', residue_spec):           # a SMILES is never spoken
        for beat in storyboard.get('beats') or []:
            text = str(beat.get('narration') or '')
            for written in (beat.get('say') or {}):
                text = text.replace(written, ' ')
            if residue_spec in text:
                add(f'{tag}: the ligand SMILES is read out in beat {beat.get("id")!r}; '
                    'name the ligand, never spell it')
                break
    contacts = shot.get('contacts') or []
    if not contacts:
        add(f'{tag}: at least one contact is required')
    if len(contacts) > MAX_CONTACTS:
        add(f'{tag}: more than {MAX_CONTACTS} contacts will not read in one pocket')
    seen = set()
    for contact in contacts:
        name, chain = str(contact.get('name') or ''), str(contact.get('chain') or '')
        if not RESIDUE.fullmatch(name):
            add(f'{tag}: contact {name!r} is not a residue name (three letters and a number, e.g. MET769)')
            continue
        if not CHAIN.fullmatch(chain):
            add(f'{tag}: contact {name}: the chain is one letter or number')
            continue
        ident = f'{name}.{chain}'
        if ident in seen:
            add(f'{tag}: contact {ident} appears twice')
        seen.add(ident)
        residue = _find_contact(model, name, chain)
        if residue is None:
            add(f'{tag}: contact {ident} is not in the complex')
        ref = contact.get('claim')
        if not ref:
            add(f'{tag}: contact {ident} takes its contact from a claim in the ledger')
            continue
        claim = claims.get(str(ref))
        if claim is None:
            add(f'{tag}: claim {ref!r} is not in the ledger')
        else:
            text = ' '.join([str(claim.get('label') or ''), str(claim.get('value') or '')])
            if ident not in text:
                add(f'{tag}: claim {ref!r} does not name contact {ident}; '
                    'nothing may be drawn that the result does not state')
        if ligand is not None and residue is not None:
            heavy = [atom for atom in ligand if atom.element.name != 'H']
            near = min((_distance(atom.pos, lig.pos) for atom in residue for lig in heavy), default=None)
            if near is not None and near > WITHIN:
                add(f'{tag}: contact {ident} has no atom within {WITHIN:g} A of the ligand '
                    f'(nearest is {near:.2f} A)')
    focus = shot.get('focus')
    if focus and focus not in {'ligand', 'pocket'}:
        add(f'{tag}: focus is "ligand" or "pocket"')
    _check_camera(shot, tag, add)


def _check_camera(shot, tag, add):
    keys = shot.get('camera') or []
    malformed = any(len(cue) != 2 or not isinstance(cue[1], dict) for cue in keys)
    if malformed:
        add(f'{tag}: camera keys are [time, {{angle, zoom, slide}}] pairs')
    if len(keys) < 2:
        add(f'{tag}: a pose shot needs at least two camera keys')
    elif not malformed:
        for time, state in keys:
            if not isinstance(time, (int, float)) or isinstance(time, bool) or time < 0:
                add(f'{tag}: camera key times are seconds or a fraction of the shot, from 0')
                break
            for field in ('angle', 'zoom', 'slide'):
                if field in state and not isinstance(state[field], (int, float)):
                    add(f'{tag}: camera {field} must be a number')
        first, last = keys[0][1], keys[-1][1]
        if (abs(float(last.get('angle', 0)) - float(first.get('angle', 0))) < 8
                and abs(float(last.get('zoom', 1)) - float(first.get('zoom', 1))) < 0.05):
            add(f'{tag}: the camera must move between its first and last key (8 degrees, or 5 percent zoom)')


# -------------------------------------------------------------------- layers

def _camera_keys(shot) -> list:
    """Camera keys for the stage: [[seconds, {angle (radians), zoom, slide}], ...]."""
    length = max(0.4, shot['end'] - shot['start'])
    keys = []
    for time, state in shot.get('camera') or []:
        at = time * length if time <= 1 else time
        keys.append([round(at, 3), {'angle': math.radians(float(state.get('angle', 0))),
                                    'zoom': float(state.get('zoom', 1)),
                                    'slide': float(state.get('slide', 0))}])
    if not keys:
        keys = [[0, {'angle': math.radians(-25), 'zoom': 1.1, 'slide': 0.0}],
                [round(length, 3), {'angle': math.radians(20), 'zoom': 1.6, 'slide': 1.0}]]
    return keys


def _cue_or_defer(cues, identifier, key, beat, explicit, targeted, shot, action, names, offset,
                 step, lead, kit):
    """A cue on its named word when the beat names it, in sequence when nothing is named, and
    deferred (held back, registered by the beat that names it) when another beat targets it."""
    cue = next((c for c in explicit if c.get('action') == action and kit._target(c) in names), None)
    if cue is None and targeted & set(names):
        return identifier                       # cued in another beat; nothing to add here
    at = kit._time_on(beat, cue, lead) if cue else shot['start'] + kit.LEAD + 0.2 + step * offset
    return kit._cue(cues, identifier, at, key, action)


def _structure_def(env, path, geo):
    """The structure entry for the complex, reusing one viewer when another shot opened the file."""
    resolved = str(path.resolve())
    for ref, existing in (env['structures'] or {}).items():
        if existing.get('file') and str(Path(existing['file']).resolve()) == resolved:
            spec = existing
            break
    else:
        ref = 'pose:' + re.sub(r'\W+', '_', path.stem).lower()
        spec = env['structures'][ref] = {
            'ref': ref, 'file': resolved, 'format': _format(path), 'pose': True,
            'chains': geo['chains'], 'centre': geo['centre'],
            'palettes': {'plain': {chain: _chain_colour(index) for index, chain in enumerate(geo['chains'])}},
            'defaultPalette': 'plain',
        }
    spec.setdefault('pose', True)
    spec.setdefault('format', _format(path))
    spec.setdefault('chains', geo['chains'])
    if not spec.get('centre'):
        spec['centre'] = geo['centre']
    focus = spec.setdefault('focus', {}) or {}
    spec['focus'] = focus
    focus.setdefault('ligand', geo['ligand'])
    focus.setdefault('pocket', geo['pocket'])
    if not spec.get('palettes'):
        spec['palettes'] = {'plain': {chain: _chain_colour(index) for index, chain in enumerate(geo['chains'])}}
    if not spec.get('defaultPalette'):
        spec['defaultPalette'] = 'plain'
    if not spec.get('residuePalettes'):
        spec['residuePalettes'] = {'plain': {'default': list(RECEPTOR)}}
    return ref, spec


def layers(shot, beat, kit, env) -> None:
    layers, cues = env['layers'], env['cues']
    explicit, targeted = env['explicit'], env['targeted']
    name = str(shot['complex'])
    path = Path(name).expanduser()
    if not path.is_absolute() and not path.is_file():
        path = env['folder'] / path
    if not path.is_file():
        raise ValueError(f"shot {shot['id']}: complex file not found: {shot['complex']!r}")
    model = path_model(path)
    ligand_def = shot.get('ligand') or {}
    ligand = _ligand_residue(model, str(ligand_def['chain']), str(ligand_def['residue']),
                             f"shot {shot['id']}", _raise)
    if ligand is None:
        raise ValueError(f"shot {shot['id']}: the ligand is not in the complex; the gate should have caught it")
    contacts = [{'name': str(c['name']), 'chain': str(c['chain']), 'claim': str(c['claim'])}
                for c in (shot.get('contacts') or [])]
    geo = geometry(path, ligand, contacts)
    ref, spec = _structure_def(env, path, geo)
    palettes = spec['residuePalettes']
    key = f"pose:{shot['id']}"
    slot = shot.get('slot') or ('hero' if (beat.get('layout') or 'top') == 'lower' else 'full')
    focus = shot.get('focus') or 'ligand'
    if focus not in spec['focus']:
        raise ValueError(f"shot {shot['id']}: structure {ref} has no focus named {focus!r}")
    shot['layers'].append({'key': ref, 'type': 'structure', 'ref': ref, 'slot': slot,
                           'camera': {'keys': _camera_keys(shot)}, 'focus': focus})
    label = str(ligand_def.get('label') or ligand.name)
    panel = layers.get(key)
    if panel is None:
        ligand_cue = _cue_or_defer(cues, f'{key}:ligand', key, beat, explicit, targeted, shot, 'show',
                                   {label, 'ligand', f'{label}/{ligand.name}'}, 0, 0.4, kit.LEAD, kit)
        registered = next((c for c in cues if c['id'] == ligand_cue), None)
        panel = layers[key] = {'type': 'pose', 'ref': ref, 'note': str(shot.get('note') or ''),
                               'ligand': {'label': label, 'cue': registered['id'] if registered else '',
                                          'point': geo['ligand']}, 'contacts': []}
    fresh = []                                       # contacts named in this beat, with the word that names them
    for contact in contacts:
        ident = f"{contact['name']}.{contact['chain']}"
        if any(entry['id'] == ident for entry in panel['contacts']):
            continue
        drawn = next(item for item in geo['contacts'] if item['ident'] == ident)
        names = {ident, contact['name'], f'{label}/{ident}', f'{label}/{contact["name"]}'}
        cue = _cue_or_defer(cues, f'{key}:{ident}', key, beat, explicit, targeted, shot, 'show',
                            names, len(panel['contacts']), 0.55, kit.LEAD, kit)
        registered = next((c for c in cues if c['id'] == cue), None)
        entry = {'id': ident, 'name': contact['name'], 'chain': contact['chain'],
                 'claim': contact['claim'], 'cue': registered['id'] if registered else '',
                 'from': drawn['from'], 'to': drawn['to']}
        panel['contacts'].append(entry)
        if registered is not None:
            fresh.append((registered['at'], len(panel['contacts']) - 1, ident))
    index = len(palettes) - 1                       # palettes accumulate over the shots of one structure
    for at, position, ident in sorted(fresh):       # the residue spoken first is the first to light
        index += 1
        palette = f'lit{index}'
        if palette not in palettes:
            palettes[palette] = {**palettes['plain'], ident: list(ACCENT)}
            for previous in range(1, index):        # each palette keeps every earlier residue lit
                for residue, colour in palettes[f'lit{previous}'].items():
                    if residue != 'default':
                        palettes[palette][residue] = colour
        cue_id = kit._cue(cues, f'{ref}:palette:{index}', at, ref, 'palette', 0.3)
        next(c for c in cues if c['id'] == cue_id)['value'] = palette
        panel['contacts'][position]['palette'] = palette
    shot['layers'].append({'key': key, 'type': 'pose', 'ref': ref, 'slot': 'frame'})


def _raise(error: str):
    raise ValueError(error)


def _format(path: Path) -> str:
    return {'ent': 'pdb', 'mmcif': 'cif'}.get(path.suffix.lstrip('.').lower(), path.suffix.lstrip('.').lower())


def _chain_colour(index: int):
    """A quiet colour per chain, so a second chain is readable next to the first."""
    colours = [(0.40, 0.48, 0.61), (0.48, 0.42, 0.55), (0.36, 0.53, 0.51), (0.54, 0.46, 0.38)]
    return list(colours[index % len(colours)])
