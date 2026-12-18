"""Docking scene pack: the 2D picture of how a ligand touches a protein, drawn the way papers
draw it (LigPlot+ / Discovery Studio style) but on the stage's dark look.

Kinds
-----
``interaction_map``
    The ligand's 2D structure (RDKit) sits at the centre of its panel; the residues it touches
    stand around it as labelled nodes. A polar contact is a dashed line, a hydrophobic contact
    is an arc with spokes (a "hydrophobic fan"), a residue whose kind the result does not state
    is a plain thin line, and ``none`` shows the residue dimmed with no contact at all. Several
    ligands sit side by side for comparison. Every residue rises in on the word that names it.

``pose_scores``
    Every docked pose of each ligand as one dot on a single score axis; the best pose is ringed
    and labelled, the range is written under the ligand's name. Fed from a CSV of poses through
    the claims ledger: each dot is one claim confirmed in the CSV.

Storyboard schema
-----------------
Shot dict for ``interaction_map``::

    {"kind": "interaction_map",
     "ligands": [{"smiles": "CC(=O)Oc1ccccc1C(=O)O", "label": "aspirin",
                  "highlight": "c1ccccc1",                     # optional SMARTS, accented in the drawing
                  "residues": [{"name": "LEU132", "chain": "B", "kind": "hydrophobic",
                                "claim": "asp_leu132"}, ...]}],
     "note": "predicted contacts"}                             # optional on-screen footnote

``kind`` is one of ``hbond``, ``polar``, ``salt_bridge`` (dashed), ``hydrophobic`` (fan) or
``none`` (dimmed, no contact); a residue without a ``kind`` draws as a plain contact. Each
residue's ``claim`` must exist in the ledger and name the residue: its ``label`` or ``value``
must contain "LEU132.B". Beat cues are optional; a cue with ``action: "show"`` and target
``"aspirin/LEU132.B"`` (or ``"LEU132.B"``, ``"aspirin/LEU132"``, ``"LEU132"``) puts that
residue on its word, and residues the beat does not name rise in sequence from the shot start.

Shot dict for ``pose_scores``::

    {"kind": "pose_scores",
     "series": [{"label": "aspirin", "poses": ["asp_p0", "asp_p1", ...]},
                {"label": "ethanol", "poses": ["et_p0", ...]}],
     "note": "all ten poses, predicted",                       # optional on-screen footnote
     "axis_note": "docking score · lower binds tighter"}       # optional axis caption

Each entry of ``poses`` is a claim whose numeric ``value`` is one pose's score; the claim's
locator confirms it in the poses CSV. The best pose is the lowest score.
"""
from __future__ import annotations

import math
import re

KINDS = ('interaction_map', 'pose_scores')
WORD = re.compile(r"[\w’'-]+", re.UNICODE)
RESIDUE = re.compile(r'[A-Z][A-Z0-9]{2}\d+$')
CHAIN = re.compile(r'[A-Za-z0-9]$')
CONTACT_KINDS = {'hbond', 'polar', 'salt_bridge', 'hydrophobic', 'none'}
MAX_LIGANDS = 3
MAX_RESIDUES = 12          # per ligand: past a dozen the panel stops being legible
MAX_SERIES = 4


def _chem():
    try:
        import chem
    except ImportError:      # the SMILES are still gate-checked by plan.py where rdkit exists
        return None
    return chem


# ---------------------------------------------------------------------- gate

def check(shot, tag, add, storyboard, claims):
    kind = shot.get('kind')
    if kind == 'interaction_map':
        _check_map(shot, tag, add, claims)
    elif kind == 'pose_scores':
        _check_scores(shot, tag, add, claims)


def _check_map(shot, tag, add, claims):
    ligands = shot.get('ligands') or []
    if not ligands:
        add(f'{tag}: an interaction map needs at least one ligand')
    if len(ligands) > MAX_LIGANDS:
        add(f'{tag}: an interaction map shows at most {MAX_LIGANDS} ligands side by side')
    chem = _chem()
    for index, ligand in enumerate(ligands, 1):
        where = f'{tag} ligand {index}'
        seen = set()
        smiles = ligand.get('smiles')
        if not smiles:
            add(f'{where}: a SMILES is required')
        elif chem is not None:
            try:
                chem.parse(smiles)
            except ValueError as error:
                add(f'{where}: {error}')
        if ligand.get('highlight') and chem is not None and smiles:
            try:
                chem._match(chem.parse(smiles), ligand['highlight'])
            except ValueError as error:
                add(f'{where}: highlight {ligand["highlight"]!r}: {error}')
        label = str(ligand.get('label') or '').strip()
        if not label:
            add(f'{where}: a label is required')
        elif len(WORD.findall(label)) > 3:
            add(f'{where}: the label "{label}" is longer than three words')
        residues = ligand.get('residues') or []
        if not residues:
            add(f'{where}: at least one residue contact is required')
        if len(residues) > MAX_RESIDUES:
            add(f'{where}: more than {MAX_RESIDUES} residues will not fit around one ligand')
        for residue in residues:
            name, chain = str(residue.get('name') or ''), str(residue.get('chain') or '')
            if not RESIDUE.fullmatch(name):
                add(f'{where}: residue {name!r} is not a residue name (three letters and a number, e.g. LEU132)')
            if not CHAIN.fullmatch(chain):
                add(f'{where}: residue {name}: the chain is one letter or number')
            contact = residue.get('kind')
            if contact is not None and contact not in CONTACT_KINDS:
                add(f'{where}: residue {name}: contact kind {contact!r} is not one of {sorted(CONTACT_KINDS)}; '
                    'leave "kind" out for a plain contact')
            ident = f'{name}.{chain}'
            if ident in seen:
                add(f'{where}: residue {ident} appears twice in the map')
            seen.add(ident)
            ref = residue.get('claim')
            if not ref:
                add(f'{where}: residue {ident} takes its contact from a claim in the ledger')
                continue
            claim = claims.get(str(ref))
            if claim is None:
                add(f'{where}: claim {ref!r} is not in the ledger')
            else:
                text = ' '.join([str(claim.get('label') or ''), str(claim.get('value') or '')])
                if ident not in text:
                    add(f'{where}: claim {ref!r} does not name residue {ident}; '
                        'nothing may be drawn that the result does not state')


def _check_scores(shot, tag, add, claims):
    series = shot.get('series') or []
    if not series:
        add(f'{tag}: pose_scores needs at least one series')
    if len(series) > MAX_SERIES:
        add(f'{tag}: pose_scores shows at most {MAX_SERIES} series')
    for item in series:
        label = str(item.get('label') or '').strip()
        if not label:
            add(f'{tag}: a series needs a label')
        elif len(WORD.findall(label)) > 3:
            add(f'{tag}: the series label "{label}" is longer than three words')
        poses = item.get('poses') or []
        if len(poses) < 2:
            add(f'{tag}: series {label}: at least two poses are needed to show a range')
        used = set()
        for ref in poses:
            claim = claims.get(str(ref))
            if not ref:
                add(f'{tag}: series {label}: every pose takes its score from a claim in the ledger')
            elif claim is None:
                add(f'{tag}: series {label}: claim {ref!r} is not in the ledger')
            else:
                value = claim.get('value')
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    add(f'{tag}: series {label}: claim {ref!r} has no numeric score')
            if str(ref) in used:
                add(f'{tag}: series {label}: claim {ref!r} appears twice')
            used.add(str(ref))


# ------------------------------------------------------------------- layers

def layers(shot, beat, kit, env):
    if shot['kind'] == 'interaction_map':
        _map_layers(shot, beat, kit, env)
    elif shot['kind'] == 'pose_scores':
        _score_layers(shot, beat, kit, env)


def _map_layers(shot, beat, kit, env):
    layers, cues = env['layers'], env['cues']
    explicit, targeted = env['explicit'], env['targeted']
    key = f"imap:{beat['id']}"
    if key not in layers:
        import chem
        ligands = [{'label': str(ligand['label']),
                    'image': chem.depict(ligand['smiles'], ligand.get('highlight'), width=560, height=440),
                    'residues': []}
                   for ligand in shot['ligands']]
        layers[key] = {'type': 'interaction_map', 'note': str(shot.get('note') or 'predicted contacts'),
                       'ligands': ligands}
    panel = layers[key]
    for ligand_def, ligand in zip(panel['ligands'], shot['ligands']):
        if not ligand_def.get('cue'):
            ligand_def['cue'] = kit._cue(cues, f"{key}:{ligand_def['label']}", round(shot['start'] + 0.05, 3),
                                         key, 'show', 0.6)
        seen = {r['id'] for r in ligand_def['residues']}
        running = len(ligand_def['residues'])
        for residue in ligand.get('residues') or []:
            ident = f"{residue['name']}.{residue['chain']}"
            if ident in seen:
                continue
            seen.add(ident)
            entry = {'id': ident, 'name': str(residue['name']), 'chain': str(residue['chain']),
                     'kind': residue.get('kind') or 'plain', 'claim': str(residue.get('claim') or '')}
            ligand_def['residues'].append(entry)
            names = {f"{ligand['label']}/{ident}", ident, f"{ligand['label']}/{entry['name']}", entry['name']}
            entry['cue'] = kit._cue_or_stagger(cues, f"{key}:{ligand_def['label']}/{ident}", key, beat,
                                               explicit, targeted, shot, 'show', names, running,
                                               step=0.45, lead=kit.LEAD)
            running += 1
    shot['layers'].append({'key': key, 'type': 'interaction_map', 'slot': shot.get('slot') or 'full'})


def _score_layers(shot, beat, kit, env):
    layers, cues = env['layers'], env['cues']
    explicit, targeted = env['explicit'], env['targeted']
    claims = env['claims']
    key = f"scores:{beat['id']}"
    if key not in layers:
        series, every = [], []
        for item in shot['series']:
            values = [float(claims[ref]['value']) for ref in item['poses']]
            series.append({'label': str(item['label']), 'values': values, 'best': values.index(min(values))})
            every += values
        low = math.floor(min(every) * 2) / 2 - 0.25
        high = math.ceil(max(every) * 2) / 2 + 0.25
        step = 0.5 if high - low <= 6 else 1.0
        ticks, value = [], low
        while value <= high + 1e-9:
            ticks.append(round(value, 2))
            value += step
        layers[key] = {'type': 'pose_scores', 'note': str(shot.get('note') or ''),
                       'axis_note': str(shot.get('axis_note') or 'docking score · lower binds tighter'),
                       'axis': {'min': low, 'max': high, 'ticks': ticks}, 'series': series}
    panel = layers[key]
    for series_def, item in zip(panel['series'], shot['series']):
        label = series_def['label']
        series_def['cues'] = [kit._cue_or_stagger(cues, f"{key}:{label}:{index}", key, beat, explicit, targeted,
                                                  shot, 'show', {f"{label}/pose/{index}", f"{label}/{index}"},
                                                  index, step=0.09)
                              for index in range(len(series_def['values']))]
        series_def['ringCue'] = kit._cue_or_stagger(cues, f"{key}:{label}:best", key, beat, explicit, targeted,
                                                    shot, 'show', {f"{label}/best"}, len(series_def['values']),
                                                    step=0.09)
    shot['layers'].append({'key': key, 'type': 'pose_scores', 'slot': shot.get('slot') or 'full'})
