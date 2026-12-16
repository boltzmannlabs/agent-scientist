// Logical drawing and text measurements shared by preparation and placement.
export function drawingBounds(m) {
  const atoms = (m.atoms ?? []).filter(
    (a) => a.visible !== false && Number.isFinite(a.x) && Number.isFinite(a.y),
  );
  if (!atoms.length) return [0, 0, 360, 220];
  const xs = atoms.map((a) => a.x),
    ys = atoms.map((a) => a.y),
    pad = 25;
  const x = Math.min(...xs) - pad,
    y = Math.min(...ys) - pad;
  return [
    x,
    y,
    Math.max(52, Math.max(...xs) - x + pad),
    Math.max(52, Math.max(...ys) - y + pad),
  ];
}
export const textWidth = (value, size) => value.length * size * 0.55;
export function wrapText(value = "", width = 160, size = 13) {
  const capacity = Math.max(8, Math.floor((width + 1e-6) / (size * 0.55))),
    lines = [];
  for (const paragraph of value.split("\n")) {
    let line = "";
    for (const word of paragraph.split(/\s+/)) {
      if (line.length + word.length + 1 > capacity && line) {
        lines.push(line);
        line = "";
      }
      // Break long uninterrupted labels too, preserving every character.
      let rest = word;
      while (rest.length > capacity) {
        if (line) {
          lines.push(line);
          line = "";
        }
        lines.push(rest.slice(0, capacity));
        rest = rest.slice(capacity);
      }
      line += (line ? " " : "") + rest;
    }
    lines.push(line);
  }
  return lines;
}
