"""Small shared reader contract; scientific interpretation stays outside readers."""
import hashlib
import numpy as np


class ReaderError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def source_file(path, data):
    """Hash the same byte snapshot decoded by the reader, without reopening it."""
    return {'path': str(path), 'sha256': hashlib.sha256(data).hexdigest()}


def require(condition, message, code='unsupported_layout'):
    if not condition:
        raise ReaderError(code, message)


def trace(id, x, y, *, label, unit, processing, **metadata):
    x, y = np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64)
    require(x.ndim == y.ndim == 1 and len(x) == len(y) and len(x) > 0,
            f'{id}: expected nonempty equal-length coordinate and intensity arrays.', 'invalid_data')
    require(np.isfinite(x).all() and np.isfinite(y).all(), f'{id}: nonfinite values.', 'invalid_data')
    return {'id': id, 'kind': 'trace', 'axes': {'x': {'label': label, 'unit': unit},
            'y': {'label': 'Intensity', 'unit': None}}, 'arrays': {'x': x, 'y': y},
            'details': {'processing': processing, **metadata}}


def view(id, title, dataset_ids, kind='line'):
    return {'id': id, 'title': title, 'kind': kind,
            'series': [{'dataset_id': d} for d in dataset_ids]}
