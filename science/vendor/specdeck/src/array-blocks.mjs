// Internal, bounded scan of retained numerical evidence. Blocks reuse their
// buffers: consumers must reduce each block before advancing the iterator.
import fs from 'node:fs';
import crypto from 'node:crypto';
const blockLength = 65536; // Aligned to a whole number of gap-mask bytes.
const stamp = s => `${s.ino}:${s.size}:${s.mtimeMs}:${s.ctimeMs}`;
const check = (ok, message) => { if (!ok) throw new Error(message); };

function openBlob(store, blob, length) {
  const identity = store.identity(blob);
  const fd = fs.openSync(store.filename(blob), fs.constants.O_RDONLY |
    (fs.constants.O_NOFOLLOW ?? 0) | (fs.constants.O_NONBLOCK ?? 0));
  try {
    const stat = fs.fstatSync(fd);
    check(stat.isFile() && stamp(stat) === identity && store.identity(blob) === identity,
      'Stored data changed before preview');
    check(stat.size === length, 'Stored array or mask length mismatch');
    return {fd, blob, identity,
      hash: store.verified.get(blob) === identity ? null : crypto.createHash('sha256')};
  } catch (error) { fs.closeSync(fd); throw error; }
}
function read(file, buffer, length, position) {
  for (let offset = 0; offset < length;) {
    const n = fs.readSync(file.fd, buffer, offset, length - offset, position + offset);
    check(n > 0, 'Incomplete stored array');
    offset += n;
  }
  file.hash?.update(buffer.subarray(0, length));
}
function finish(store, file) {
  check(stamp(fs.fstatSync(file.fd)) === file.identity && store.identity(file.blob) === file.identity,
    'Stored data changed during preview');
  if (file.hash) check(file.hash.digest('hex') === file.blob.slice(7),
    'Stored data checksum mismatch: ' + file.blob);
  store.verified.set(file.blob, file.identity);
  if (store.verified.size > 10000) store.verified.delete(store.verified.keys().next().value);
}
export function* arrayBlocks(store, ref) {
  const width = store.validateRef(ref);
  let input, mask;
  try {
    input = openBlob(store, ref.blob, ref.length * width);
    if (ref.nulls) mask = openBlob(store, ref.nulls, Math.ceil(ref.length / 8));
    const capacity = Math.min(blockLength, ref.length);
    const bytes = Buffer.allocUnsafe(capacity * width);
    const missing = mask ? Buffer.allocUnsafe(Math.ceil(capacity / 8)) : null;
    const values = new Float64Array(capacity);
    for (let offset = 0; offset < ref.length; offset += blockLength) {
      const count = Math.min(capacity, ref.length - offset);
      read(input, bytes, count * width, offset * width);
      if (mask) {
        read(mask, missing, Math.ceil(count / 8), offset / 8);
        if (offset + count === ref.length && count % 8)
          check((missing[Math.ceil(count / 8) - 1] >> (count % 8)) === 0, 'Invalid null mask padding');
      }
      for (let i = 0; i < count; i++) {
        const value = width === 8 ? bytes.readDoubleLE(i * width) : bytes.readFloatLE(i * width);
        check(Number.isFinite(value), 'Stored arrays require finite numbers');
        values[i] = missing && (missing[i >> 3] & (1 << (i & 7))) ? NaN : value;
      }
      yield {offset, values: values.subarray(0, count),
        bytes: bytes.subarray(0, count * width),
        missing: missing?.subarray(0, Math.ceil(count / 8))};
    }
    finish(store, input);
    if (mask) finish(store, mask);
  } finally {
    try { if (input) fs.closeSync(input.fd); }
    finally { if (mask) fs.closeSync(mask.fd); }
  }
}
