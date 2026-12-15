// Text widths from the bundled Inter fonts (advance widths from the cmap and hmtx tables; kerning ignored).
// Used only to lay out labels and legends; Typst sets the actual glyphs.
import fs from 'node:fs';

function parse(file) {
  const b = fs.readFileSync(file), u16 = o => b.readUInt16BE(o), u32 = o => b.readUInt32BE(o);
  const tables = {};
  for (let i = 0, n = u16(4); i < n; i++) tables[b.toString('latin1', 12 + 16 * i, 16 + 16 * i)] = u32(20 + 16 * i);
  const unitsPerEm = u16(tables.head + 18), metrics = u16(tables.hhea + 34);
  const advance = gid => u16(tables.hmtx + 4 * Math.min(gid, metrics - 1));
  // cmap: prefer a format 12 (full Unicode) subtable, else format 4 (BMP).
  const cmap = tables.cmap, glyphs = new Map(); let best = null;
  for (let i = 0, n = u16(cmap + 2); i < n; i++) {
    const off = cmap + u32(cmap + 8 + 8 * i), format = u16(off);
    if (format === 12 || (format === 4 && !best)) best = off;
  }
  if (u16(best) === 12) {
    for (let i = 0, n = u32(best + 12); i < n; i++) {
      const g = best + 16 + 12 * i, start = u32(g), end = u32(g + 4), gid = u32(g + 8);
      for (let c = start; c <= end; c++) glyphs.set(c, gid + c - start);
    }
  } else {
    const segs = u16(best + 6) / 2, ends = best + 14, starts = ends + 2 * segs + 2, deltas = starts + 2 * segs, ranges = deltas + 2 * segs;
    for (let s = 0; s < segs; s++) {
      const end = u16(ends + 2 * s), start = u16(starts + 2 * s), delta = u16(deltas + 2 * s), range = u16(ranges + 2 * s);
      for (let c = start; c <= end && c !== 0xffff; c++) {
        const gid = range ? u16(ranges + 2 * s + range + 2 * (c - start)) : c;
        glyphs.set(c, gid ? (gid + (range ? delta : 0)) & 0xffff : 0);
      }
    }
  }
  return {unitsPerEm, advance, glyphs};
}

const faces = new Map();
export function textWidth(fontDir, s, size, weight = 400) {
  const file = fontDir + ({400: 'Inter-Regular.otf', 500: 'Inter-Medium.otf', 600: 'Inter-SemiBold.otf', 700: 'Inter-Bold.otf'}[weight] ?? 'Inter-Regular.otf');
  if (!faces.has(file)) faces.set(file, parse(file));
  const f = faces.get(file);
  let units = 0;
  for (const ch of String(s)) units += f.advance(f.glyphs.get(ch.codePointAt(0)) ?? 0);
  return units / f.unitsPerEm * size;
}
