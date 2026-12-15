"""Conservative SpectralWorks readers for the observed SWX directory / SWRX array layouts.

This is a layout-scoped interoperability reader, not a vendor-certified format
implementation. Fixed HEADER_SIZE belongs to the recognised header layout;
all subsequent positions and scan/point counts come from the file itself.
"""
from pathlib import Path
import struct
import zlib
import numpy as np
from common import ReaderError, require, source_file, trace, view

HEADER_SIZE = 1469
HEADER_SIGNATURE = bytes.fromhex('8d9cf9a0000001000600')
MAX_BYTES = 512 * 1024 * 1024
MAX_SCANS = 20000
MAX_POINTS = 20000000
SWX_LAYOUT = 'directory-header-8d9cf9a0-000001000600-centroid'
SWRX_LAYOUT = 'msgpack-root21-channel18-peak36'


def read_bytes(path):
    p = Path(path).resolve(strict=True)
    require(p.is_file(), 'Select one SWX or SWRX file, not a directory or archive.', 'invalid_path')
    with p.open('rb') as stream:
        data = stream.read(MAX_BYTES + 1)
    require(len(data) <= MAX_BYTES, 'Reader file-size limit is 512 MiB; prepare larger files externally.', 'resource_limit')
    return p, data


class Cursor:
    def __init__(self, data, start=0, stop=None):
        self.data, self.pos = memoryview(data)[start:stop], 0

    def take(self, count):
        require(0 <= count <= len(self.data) - self.pos, 'Truncated SpectralWorks section.', 'invalid_data')
        data = self.data[self.pos:self.pos + count]
        self.pos += count
        return data

    def number(self, fmt):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]

    def array(self):
        count = self.number('<I')
        require(0 < count <= MAX_SCANS, 'Unsupported array size or reader scan limit exceeded.', 'resource_limit')
        result = np.frombuffer(self.take(8 * count), '<f8')
        require(np.isfinite(result).all(), 'Nonfinite section values.', 'invalid_data')
        return result

    def end(self):
        require(self.pos == len(self.data), 'Unrecognised trailing section data.')


def text_field(data):
    # Source labels are data, never executable instructions.
    return bytes(data).split(b'\0', 1)[0].decode('utf-8')


def processing(format, layout, description):
    return {'reader': 'specdeck.' + format, 'reader_version': 1,
            'layout': layout, 'description': description}


def read_swx(path):
    p, data = read_bytes(path)
    require(data[:10] == HEADER_SIGNATURE, 'Unsupported SWX header/version; use external preparation.')
    directory = Cursor(data, HEADER_SIZE)
    count = directory.number('<H')
    require(7 <= count <= 64, 'Unsupported SWX section directory.')
    entries = {}
    for _ in range(count):
        kind, offset = directory.number('<H'), directory.number('<I')
        require(kind not in entries and 0 <= offset < len(data), 'Invalid SWX directory entry.')
        entries[kind] = offset
    require(entries.get(0) == 0 and entries.get(1) == HEADER_SIZE and
            {2, 3, 4, 5, 6, 10}.issubset(entries), 'Required SWX sections missing.')
    positions = sorted(entries.values())
    require(len(set(positions)) == len(positions), 'Overlapping SWX section offsets.')
    require(min(v for k, v in entries.items() if k not in (0, 1)) >= HEADER_SIZE + directory.pos,
            'SWX payload overlaps directory.')
    def section(kind):
        start = entries[kind]
        stop = next((v for v in positions if v > start), len(data))
        return Cursor(data, start, stop)
    labels = section(2)
    n_channels = labels.number('<H')
    require(0 < n_channels <= 256, 'Unsupported channel count.')
    names = [text_field(labels.take(1024)) for _ in range(n_channels)]
    labels.end()
    properties = section(10)
    n_properties = properties.number('<H')
    require(n_properties <= 128, 'Unsupported property count.')
    props = {}
    for _ in range(n_properties):
        key, value = text_field(properties.take(1024)), text_field(properties.take(1024))
        require(key not in props, 'Duplicate SWX property.')
        props[key] = value
    properties.end()
    require(props.get('DataType') == 'Centroid', 'Native SWX support is centroid only; prepare other representations externally.', 'unsupported_representation')
    vectors = []
    for kind in (3, 4, 5):
        c = section(kind)
        vectors.append(c.array())
        c.end()
    times, tic, bpc = vectors
    n = len(times)
    require(len(tic) == len(bpc) == n, 'Scan/header lengths differ.', 'invalid_data')
    spectra = section(6)
    require(spectra.number('<B') == 1, 'Unsupported SWX compression encoding.', 'unsupported_encoding')
    require(spectra.number('<I') == n, 'Spectrum count differs from header.', 'invalid_data')
    total = spectra.number('<I')
    require(0 < total <= MAX_POINTS, 'Reader point-count limit exceeded.', 'resource_limit')
    def block(dtype, size):
        compressed = spectra.take(spectra.number('<I'))
        expected = size * np.dtype(dtype).itemsize
        decoder = zlib.decompressobj()
        raw = decoder.decompress(compressed, expected + 1)
        require(len(raw) == expected and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
                'Compressed block has unexpected size or trailing data.', 'invalid_data')
        return np.frombuffer(raw, dtype)
    counts, channels = block('<u4', n), block('<u2', n)
    require(int(counts.sum()) == total and np.all(channels < n_channels), 'Invalid scan offsets or channel indices.', 'invalid_data')
    mz, intensity = block('<f8', total), block('<f8', total)
    spectra.end()
    require(np.isfinite(mz).all() and np.isfinite(intensity).all(), 'Nonfinite scan values.', 'invalid_data')
    datasets, views, warnings = [], [], []
    proc = processing('spectralworks-swx', SWX_LAYOUT, 'Stored centroid arrays decoded without filtering, rounding, scaling or normalization. Retention times are minutes in this supported layout.')
    offsets = np.r_[0, np.cumsum(counts, dtype=np.int64)]
    sums, maxima = [], []
    empty = []
    for i in range(n):
        lo, hi = int(offsets[i]), int(offsets[i + 1])
        x, y = mz[lo:hi], intensity[lo:hi]
        require(np.all(np.diff(x) >= 0), f'Scan {i}: unsorted m/z.', 'invalid_data')
        sums.append(float(y.sum()))
        maxima.append(float(y.max()) if len(y) else 0.)
        if not len(y):
            empty.append(i)
            continue  # No invented points: explicit empty-scan inventory in diagnostics.
        datasets.append(trace(f'scan-{i}', x, y, label='m/z', unit='Th', processing=proc,
                              scan_index=i, retention_time_min=float(times[i]), channel_index=int(channels[i]),
                              channel_label=names[int(channels[i])], representation='centroid'))
    checks = {'scan_count': n, 'point_count': total, 'channel_count': n_channels,
              'tic_consistent': bool(np.allclose(sums, tic, rtol=1e-9, atol=1e-9)),
              'bpc_consistent': bool(np.allclose(maxima, bpc, rtol=1e-9, atol=1e-9)),
              'retention_time_range_min': [float(times.min()), float(times.max())],
              'mz_range': [float(mz.min()), float(mz.max())]}
    for key in ('tic_consistent', 'bpc_consistent'):
        if not checks[key]:
            warnings.append(f'{key}: stored chromatogram differs from scan values; preserved both without recalculation.')
    if empty:
        warnings.append(f'{len(empty)} empty scans recorded in diagnostics; no artificial spectra created.')
    for ch, name in enumerate(names):
        select = np.flatnonzero(channels == ch)
        if not len(select):
            continue
        require(np.all(np.diff(times[select]) >= 0), f'Channel {ch}: nonmonotonic retention times.', 'invalid_data')
        for key, values in [('tic', tic), ('bpc', bpc)]:
            id = f'channel-{ch}-{key}'
            datasets.append(trace(id, times[select], values[select], label='Retention time', unit='min',
                                  processing=proc, channel_index=ch, channel_label=name))
            views.append(view(id, f'LC–MS · channel {ch + 1} · {key.upper()}', [id]))
        eligible = [int(i) for i in select if counts[i] > 0]
        if eligible:
            apex = max(eligible, key=lambda i: tic[i])
            views.append(view(f'channel-{ch}-spectrum', f'MS · channel {ch + 1} · {times[apex]:.3f} min', [f'scan-{apex}'], 'sticks'))
    omitted = sorted(set(entries) - {0, 1, 2, 3, 4, 5, 6, 10})
    # Section 9 carries auxiliary vectors in this layout. Meaning/units are not
    # established, so expose the numbers without inventing a detector identity.
    if 9 in entries:
        aux = section(9)
        x, y = aux.array(), aux.array()
        tail = aux.take(len(aux.data) - aux.pos)
        require(tail == bytes(24), 'Unsupported auxiliary section trailer.')
        datasets.append(trace('auxiliary-9', x, y, label='Stored coordinate', unit=None,
                              processing=processing('spectralworks-swx', SWX_LAYOUT, 'Section 9 auxiliary vectors; detector identity and units not established.')))
        views.append(view('auxiliary-9', 'Auxiliary trace · units unknown', ['auxiliary-9']))
        omitted.remove(9)
        warnings.append('Section 9 auxiliary vectors retained; detector identity and units are unknown.')
    if omitted:
        warnings.append(f'Uninterpreted SWX sections remain in original: {omitted}.')
    return {'files': [source_file(p, data)], 'datasets': datasets, 'views': views, 'warnings': warnings,
            'summary': checks, 'validation': {**checks, 'empty_scan_indices': empty,
            'channel_labels': names, 'section_offsets': entries, 'uninterpreted_sections': omitted,
            'layout': SWX_LAYOUT, 'vendor_certified': False}}


def read_swrx(path):
    import msgpack
    p, data = read_bytes(path)
    try:
        tree = msgpack.unpackb(data, raw=False, max_array_len=MAX_POINTS, max_map_len=10000,
                              max_str_len=1024 * 1024, max_bin_len=MAX_BYTES, max_ext_len=1024 * 1024)
    except (ValueError, msgpack.UnpackException) as exc:
        raise ReaderError('unsupported_layout', f'Cannot decode SWRX MessagePack: {exc}') from exc
    require(isinstance(tree, list) and len(tree) == 21 and isinstance(tree[6], list) and len(tree[6]) == 10,
            'Unsupported SWRX root layout; prepare this version externally.')
    require(tree[14] == 'SPECTRALWORKS' and tree[6][4] == 'SPECTRALWORKS$' and tree[6][5] == 'SPECTRALWORKS',
            'Unrecognised SWRX vendor markers; no positional guesses made.')
    channels = tree[6][0]
    require(isinstance(channels, list) and 0 < len(channels) <= 256, 'Unsupported SWRX channel layout.')
    datasets, views = [], []
    warnings = ['Vendor-processed results: processing fields are not fully interpreted. Peak-associated spectra may be selected subsets; they are not asserted to be complete acquired scans.']
    proc = processing('spectralworks-swrx', SWRX_LAYOUT, 'Stored vendor-processed values preserved; processing method not inferred from positional fields.')
    peak_count = 0
    def pairs(id, values, label, unit, **metadata):
        require(isinstance(values, list), f'{id}: unsupported pair list.')
        if not values:
            warnings.append(f'{id}: empty stored array; no spectrum invented.')
            return False
        require(all(isinstance(row, list) and len(row) == 2 and all(type(v) in (int, float) for v in row) for row in values),
                f'{id}: expected numerical pairs.')
        require(all(type(v) is float or float(v) == v for row in values for v in row),
                f'{id}: integer cannot be preserved exactly as float64.', 'unsupported_encoding')
        a = np.asarray(values, dtype=np.float64)
        datasets.append(trace(id, a[:, 0], a[:, 1], label=label, unit=unit, processing=proc, **metadata))
        return True
    for ch, c in enumerate(channels):
        require(isinstance(c, list) and len(c) == 18 and isinstance(c[1], str) and isinstance(c[17], list),
                'Unsupported SWRX channel record; no positional guesses made.')
        name = c[1]
        id = f'channel-{ch}-processed'
        if pairs(id, c[4], 'Retention time', 'min', channel_index=ch, channel_label=name):
            views.append(view(id, f'LC–MS · channel {ch + 1} · vendor-processed', [id]))
        for k, peak in enumerate(c[17]):
            require(isinstance(peak, list) and len(peak) == 36 and type(peak[3]) in (int, float) and np.isfinite(peak[3]),
                    'Unsupported SWRX peak record.')
            peak_count += 1
            ids = []
            for field in (27, 31):
                id = f'channel-{ch}-peak-{k}-field-{field}'
                if pairs(id, peak[field], 'm/z', 'Th', channel_index=ch, channel_label=name,
                         retention_time_min=peak[3], vendor_field_index=field, vendor_peak_index=k):
                    ids.append(id)
            if ids:
                v = view(f'channel-{ch}-peak-{k}', f'MS · channel {ch + 1} · {peak[3]:.3f} min · processed', ids, 'sticks')
                for s, id in zip(v['series'], ids):
                    s['label'] = 'Vendor spectrum · field ' + id.rsplit('-', 1)[1]
                views.append(v)
    require(datasets, 'SWRX contains no supported numerical arrays.', 'unsupported_representation')
    summary = {'channel_count': len(channels), 'peak_count': peak_count}
    return {'files': [source_file(p, data)], 'datasets': datasets, 'views': views,
            'summary': summary, 'warnings': warnings,
            'validation': {**summary, 'layout': SWRX_LAYOUT, 'vendor_certified': False,
                           'processing_fields_interpreted': False, 'compared_to_acquired_scans': False}}
