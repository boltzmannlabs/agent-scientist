"""Fixed format dispatch and common float64 packaging for native readers."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

# -I excludes ambient imports; only add this packaged reader directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import require
import bruker_pdata
import spectralworks


def bruker(path):
    d = bruker_pdata.read(path)
    dataset = {k: d[k] for k in ('kind', 'axes', 'arrays')}
    dataset['details'] = {'processing': d['processing']}
    dataset['id'] = 'spectrum'
    return {'files': d['files'], 'datasets': [dataset], 'views': [{
        'id': 'spectrum', 'title': d['label'],
        'kind': 'contour' if d['kind'] == 'grid' else 'line',
        'series': [{'dataset_id': 'spectrum'}]}], 'summary': d['summary'],
        'warnings': d['warnings'], 'validation': {'shape': d['summary']['shape'],
        'calibrated_coordinates': True, 'finite_values': True, 'real_component_only': True}}


READERS = {'bruker-pdata': bruker, 'spectralworks-swx': spectralworks.read_swx,
           'spectralworks-swrx': spectralworks.read_swrx}


def prepare(request):
    reader = READERS.get(request['format'])
    require(reader is not None, 'Unsupported format; prepare arrays externally.', 'unsupported_format')
    decoded = reader(request['path'])
    out = Path(request['output_dir'])
    for index, dataset in enumerate(decoded['datasets']):
        arrays = {}
        for name, values in dataset.pop('arrays').items():
            require(name in ('x', 'y', 'z'), 'Invalid reader array name.', 'invalid_data')
            raw = np.asarray(values, dtype='<f8').tobytes()
            file = out / f'{index}-{name}.f64'
            file.write_bytes(raw)
            arrays[name] = {'file': out.name + '/' + file.name, 'dtype': 'float64-le',
                            'length': len(raw)//8, 'sha256': hashlib.sha256(raw).hexdigest()}
        dataset['data'] = arrays
    return decoded


if __name__ == '__main__':
    try:
        result = prepare(json.load(sys.stdin))
        print(json.dumps({'ok': True, 'decoded': result}, allow_nan=False))
    except Exception as exc:
        code = getattr(exc, 'code', 'missing_file' if isinstance(exc, FileNotFoundError) else 'decode_failed')
        print(json.dumps({'ok': False, 'code': code, 'message': str(exc)}))
