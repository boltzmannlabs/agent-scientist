"""Decode one explicitly selected processed Bruker 1D/2D real component."""
from pathlib import Path
import hashlib
import math
import warnings
import numpy as np
import nmrglue as ng


class ReaderError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def read(path):
    root = Path(path).resolve(strict=True)
    if not root.is_dir():
        raise ReaderError('invalid_path', 'Select the exact processed pdata directory, not an archive or individual file.')
    if (root / '3rrr').exists() or (root / 'proc3s').exists():
        raise ReaderError('unsupported_representation', 'This reader supports processed 1D/2D real spectra; prepare other representations externally.')
    components = [f for f in ('1r', '2rr') if (root / f).is_file()]
    if len(components) != 1:
        raise ReaderError('unsupported_representation', 'Select a directory containing exactly one of 1r or 2rr. Raw FIDs and alternative components need external preparation.')
    component = components[0]
    names = ['procs'] + (['proc2s'] if component == '2rr' else [])
    used = [root / component]
    pars = {}
    for name in names:
        file = root / name
        if not file.is_file():
            raise ReaderError('missing_companion', f'Missing required {name} beside {component}.')
        pars[name] = ng.bruker.read_jcamp(str(file))
        used.append(file)
    for p in pars.values():
        for key in ('SI', 'SF', 'SW_p', 'OFFSET'):
            if key not in p or not math.isfinite(float(p[key])):
                raise ReaderError('invalid_metadata', f'Missing or nonfinite {key}; cannot reconstruct calibrated coordinates.')
        if int(p['SI']) != p['SI'] or p['SI'] < 2 or p['SF'] <= 0 or p['SW_p'] <= 0:
            raise ReaderError('invalid_metadata', 'SI must be an integer >= 2; SF and SW_p must be positive.')
    if component == '2rr':
        for name, p in pars.items():
            xdim = p.get('XDIM')
            if (not isinstance(xdim, (int, float)) or not math.isfinite(xdim)
                    or int(xdim) != xdim or xdim <= 0
                    or int(p['SI']) % int(xdim) != 0):
                raise ReaderError('unsupported_layout', f'{name}: XDIM must be a positive integer dividing SI for this blocked 2D layout; prepare other layouts externally.')
    procs = pars['procs']
    if procs.get('BYTORDP') not in (0, 1) or procs.get('DTYPP') not in (0, 2):
        raise ReaderError('unsupported_encoding', 'Explicit BYTORDP (0/1) and DTYPP (0/2) are required; do not guess binary encoding.')
    nc = procs.get('NC_proc')
    if nc is None or not math.isfinite(float(nc)):
        raise ReaderError('invalid_metadata', 'NC_proc is required for intensity scaling.')
    expected = tuple(int(pars[n]['SI']) for n in reversed(names))
    itemsize = 8 if procs['DTYPP'] == 2 else 4
    if (root / component).stat().st_size != math.prod(expected) * itemsize:
        raise ReaderError('unsupported_layout', 'Binary size does not match SI dimensions. Truncated, padded or partial layouts need explicit external preparation.')
    # Read only the named files. Never discover neighbouring experiments.
    with warnings.catch_warnings(record=True) as notes:
        warnings.simplefilter('always')
        _, data = ng.bruker.read_pdata(str(root), bin_files=[component], procs_files=names, read_acqus=False)
    if data.shape != expected or not np.isfinite(data).all():
        raise ReaderError('invalid_data', f'Decoded shape {data.shape} differs from {expected}, or data contains nonfinite values.')
    if any('submatrix' in str(n.message).lower() or 'shape' in str(n.message).lower() for n in notes):
        raise ReaderError('unsupported_layout', '; '.join(str(n.message) for n in notes))
    acq = {}
    for name in ['acqus'] + (['acqu2s'] if len(expected) == 2 else []):
        file = root.parent.parent / name
        if file.is_file():
            acq[name] = ng.bruker.read_jcamp(str(file))
            used.append(file)
    def axis(name, acquisition):
        p = pars[name]
        nucleus = str(p.get('AXNUC') or acq.get(acquisition, {}).get('NUC1') or '').strip('<>')
        return {
            'label': nucleus or ('F2' if name == 'procs' else 'F1'),
            'unit': 'ppm', 'quantity': 'nmr_chemical_shift',
        }
    def coordinates(name):
        p = pars[name]
        return float(p['OFFSET']) - np.arange(int(p['SI']), dtype=np.float64) * float(p['SW_p']) / float(p['SF']) / int(p['SI'])
    axes = {'x': axis('procs', 'acqus')}
    arrays = {'x': coordinates('procs')}
    if len(expected) == 2:
        axes.update(y=axis('proc2s', 'acqu2s'), z={'label': 'Intensity', 'unit': None})
        arrays.update(y=coordinates('proc2s'), z=data.ravel(order='C'))
    else:
        axes['y'] = {'label': 'Intensity', 'unit': None}
        arrays['y'] = data
    pulse = str(acq.get('acqus', {}).get('PULPROG', ''))
    label = next((name for name in ('HSQC', 'HMBC', 'NOESY', 'ROESY', 'TOCSY', 'COSY') if name.lower() in pulse.lower()), None)
    if not label:
        label = {'1H': '¹H NMR', '13C': '¹³C NMR', '19F': '¹⁹F NMR', '31P': '³¹P NMR'}.get(axes['x']['label'], 'NMR spectrum')
        if 'dept' in pulse.lower():
            label = 'DEPT'  # Pulse program alone may not establish flip angle.
    if len(expected) == 1 and label in ('HSQC', 'HMBC', 'NOESY', 'ROESY', 'TOCSY', 'COSY'):
        label += ' · processed trace'
    files = [{'path': str(f), 'sha256': hashlib.sha256(f.read_bytes()).hexdigest()} for f in used]
    return {
        'arrays': arrays, 'axes': axes, 'label': label,
        'kind': 'grid' if len(expected) == 2 else 'trace',
        'files': files,
        'processing': {
            'reader': 'specdeck.bruker-pdata', 'reader_version': 1, 'nmrglue_version': ng.__version__,
            'component': component, 'parameters': {n: {k: p[k] for k in ('SI', 'SF', 'SW_p', 'OFFSET', 'NC_proc', 'BYTORDP', 'DTYPP', 'XDIM', 'AXNUC') if k in p} for n, p in pars.items()}, 'pulse_program': pulse,
            'description': 'Decoded existing real spectrum with nmrglue; NC_proc scaling applied. Coordinates = OFFSET - index * SW_p / SF / SI. No Fourier transform, phase, baseline, reference or intensity normalization changes.',
        },
        'warnings': [str(n.message) for n in notes],
        'summary': {'shape': list(data.shape), 'intensity_range': [float(data.min()), float(data.max())]},
    }
