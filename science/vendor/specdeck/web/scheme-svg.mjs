import { resolveMoleculeDrawing } from "./molecule-drawing.mjs";
import { layoutScheme, arcPoint } from "./scheme-model.mjs";
import { pathLength, samplePath } from "./scheme-geometry.mjs";
import { projectConformer } from "./conformer.mjs";
export const xml = (s) =>
  String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
const num = (n) => Number(n.toFixed(2));
// Offset each shaft along its local normal. Curves use concentric circles or
// sampled parallel curves; translating an entire bent path is not an offset.
export function arrowShaft(c, offset = 0) {
  if (c.arc) {
    const arc = c.arc,
      sign = Math.sign(arc.endAngle - arc.startAngle),
      r = arc.radius - offset * sign;
    const first = arcPoint(arc, 0, r),
      last = arcPoint(arc, 1, r),
      tangent = (a) => [-Math.sin(a) * sign, Math.cos(a) * sign];
    const ta = tangent(arc.startAngle),
      tb = tangent(arc.endAngle);
    return {
      path: `M${first.map(num)} A${num(r)},${num(r)} 0 ${Math.abs(arc.endAngle - arc.startAngle) > Math.PI ? 1 : 0} ${sign > 0 ? 1 : 0} ${last.map(num)}`,
      first,
      last,
      startNext: first.map((n, i) => n + ta[i]),
      endPrevious: last.map((n, i) => n - tb[i]),
      radius: r,
    };
  }
  const ps = c.points;
  let p =
    ps.length === 3 && offset
      ? Array.from({ length: 33 }, (_, i) => {
          const t = i / 32;
          return [0, 1].map(
            (k) =>
              (1 - t) ** 2 * ps[0][k] +
              2 * (1 - t) * t * ps[1][k] +
              t * t * ps[2][k],
          );
        })
      : ps;
  if (offset) {
    const normals = p.slice(1).map((b, i) => {
      const a = p[i],
        len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      return [-(b[1] - a[1]) / len, (b[0] - a[0]) / len];
    });
    p = p.map((a, i) => {
      const before = normals[Math.max(0, i - 1)],
        after = normals[Math.min(i, normals.length - 1)];
      const sum = before.map((n, k) => n + after[k]),
        den = 1 + before[0] * after[0] + before[1] * after[1];
      const delta = den > 0.25 ? sum.map((n) => n / den) : after;
      return a.map((n, k) => num(n + delta[k] * offset));
    });
  }
  const first = p[0],
    last = p.at(-1),
    path =
      ps.length === 3 && !offset
        ? `M${first} Q${p[1]} ${last}`
        : `M${p.map((a) => a.join(",")).join(" L")}`;
  return {
    path,
    first,
    last,
    startNext: p[1],
    endPrevious: p.at(-2),
    points: p,
  };
}
export function arrowSVG(c) {
  if (pathLength(samplePath(c.points)) < 1) return "";
  const shaft = arrowShaft(c);
  // A half-head is on the left of its direction of travel: top shaft points
  // right with its barb above; bottom shaft points left with its barb below.
  const head = (p, q, half = false) => {
    const a = Math.atan2(p[1] - q[1], p[0] - q[0]),
      dx = Math.cos(a),
      dy = Math.sin(a),
      x = p[0] - 10 * dx,
      y = p[1] - 10 * dy;
    return `<path d="M${num(half ? x + 5 * dy : x - 5 * dy)},${num(half ? y - 5 * dx : y + 5 * dx)} L${p}${half ? "" : ` L${num(x + 5 * dy)},${num(y - 5 * dx)}`}"/>`;
  };
  const kind = c.arrow ?? "forward";
  let out = "";
  if (["equilibrium", "reversible", "retrosynthetic"].includes(kind)) {
    for (const sign of [-1, 1]) {
      const p = arrowShaft(c, sign * 4);
      out += `<path d="${p.path}"/>`;
      if (kind !== "retrosynthetic")
        out +=
          sign === -1
            ? head(p.last, p.endPrevious, kind === "equilibrium")
            : head(p.first, p.startNext, kind === "equilibrium");
    }
    if (kind === "retrosynthetic") out += head(shaft.last, shaft.endPrevious);
  } else {
    out += `<path d="${shaft.path}"/>` + head(shaft.last, shaft.endPrevious);
    if (kind === "resonance") out += head(shaft.first, shaft.startNext);
    if (kind === "blocked") {
      const [x, y] = c.mid;
      out += `<path d="M${x - 7},${y - 7} l14,14 M${x + 7},${y - 7} l-14,14"/>`;
    }
  }
  return `<g fill="none" stroke="#44403c" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${out}</g>`;
}
export function textSVG(
  lines,
  x,
  y,
  { size = 13, anchor = "middle", weight = 400, color = "#44403c" } = {},
) {
  return `<text x="${x}" y="${y}" text-anchor="${anchor}" font-family="Arial, sans-serif" font-size="${size}" font-weight="${weight}" fill="${color}">${lines.map((s, i) => `<tspan x="${x}" dy="${i ? size + 4 : 0}">${xml(s)}</tspan>`).join("")}</text>`;
}
export function schemeDecorationSVG(layout) {
  let out = "";
  for (const b of layout.roots.filter((b) => b.group?.separator === "plus"))
    for (let i = 1; i < b.members.length; i++) {
      const p = b.members[i];
      out += textSVG(["+"], p.x - b.gap / 2, b.y + b.drawingHeight / 2 + 6, {
        size: 21,
        color: "#78716c",
      });
    }
  for (const c of layout.connections)
    out += `<g class="scheme-arrows" data-connection-id="${xml(c.id)}">${arrowSVG(c)}</g>`;
  for (const c of layout.connections) {
    out +=
      `<g class="scheme-connection-labels" data-connection-id="${xml(c.id)}">` +
      ["above", "below"]
        .filter((side) => c[side].some(Boolean))
        .map((side) =>
          textSVG(c[side], ...c.labelPositions[side], { size: 12 }),
        )
        .join("") +
      "</g>";
  }
  for (const b of layout.items)
    out += textSVG(b.captionLines, b.x + b.w / 2, b.y + b.drawingHeight + 23, {
      weight: 500,
    });
  if (layout.noteLines.length) {
    const y = layout.y + layout.drawingHeight + 5;
    out += `<path d="M${layout.x + 15},${y} h${layout.width - 30}" stroke="#e7e5e1"/>`;
    out += textSVG(layout.noteLines, layout.x + 15, y + 26, {
      anchor: "start",
      color: "#78716c",
    });
  }
  return out;
}
function molecularSVG(b, m) {
  if (b.item.representation === "3d") {
    const p = projectConformer(
      m.geometry.coordinates,
      ...(b.item.orientation ?? [0.25, -0.2, 1]),
    );
    const entries = [];
    for (const bond of m.bonds) {
      const [a, b] = bond.atoms.map((id) => p[id]),
        count = bond.order === "triple" ? 3 : bond.order === "double" ? 2 : 1,
        len = Math.hypot(b.x - a.x, b.y - a.y) || 1,
        dx = -(b.y - a.y) / len,
        dy = (b.x - a.x) / len;
      let element = "";
      for (let i = 0; i < count; i++) {
        const offset = (i - (count - 1) / 2) * 4;
        element += `<line x1="${a.x + dx * offset}" y1="${a.y + dy * offset}" x2="${b.x + dx * offset}" y2="${b.y + dy * offset}" stroke="#78716c" stroke-width="${count === 1 ? 3 : 1.8}" stroke-linecap="round"${bond.order === "aromatic" ? ' stroke-dasharray="5 3"' : ""}/>`;
      }
      entries.push({ z: (a.z + b.z) / 2 - 0.01, element });
    }
    const colors = {
      C: "#57534e",
      H: "#f5f5f4",
      N: "#2563eb",
      O: "#dc2626",
      F: "#16a34a",
      Cl: "#16a34a",
      Br: "#92400e",
      I: "#7c3aed",
      S: "#eab308",
      P: "#ea580c",
    };
    for (const a of m.atoms) {
      const q = p[a.id],
        r = a.element === "H" ? 4.2 : 6.2;
      entries.push({
        z: q.z,
        element: `<circle cx="${q.x}" cy="${q.y}" r="${r}" fill="${colors[a.element] ?? "#0f766e"}" stroke="#57534e" stroke-width="0.6"/><circle cx="${q.x - 1.4}" cy="${q.y - 1.6}" r="${r * 0.32}" fill="#ffffff" opacity="0.45"/>`,
      });
    }
    const out = entries
      .sort((a, b) => a.z - b.z)
      .map((e) => e.element)
      .join("");
    return `<svg x="${b.x}" y="${b.y}" width="${b.w}" height="${b.drawingHeight}" viewBox="0 0 360 220">${out}</svg>`;
  }
  const content = m.svg
    .replace(/^.*?<svg[^>]*>/s, "")
    .replace(/<\/svg>\s*$/, "");
  return `<svg x="${b.x}" y="${b.y}" width="${b.w}" height="${b.drawingHeight}" viewBox="${b.bounds.join(" ")}">${content}</svg>`;
}
export function renderSchemeSVG(view, molecules, assets = []) {
  const layout = layoutScheme(view, molecules, assets);
  let contents = schemeDecorationSVG(layout);
  for (const b of layout.items) {
    const i = b.item;
    if (i.kind === "molecule")
      contents += molecularSVG(b, resolveMoleculeDrawing(molecules[i.molecule_id], i));
    else if (i.kind === "text")
      contents += textSVG(
        i.text.split("\n"),
        b.x + b.w / 2,
        b.y + b.drawingHeight / 2 + 7 - (i.text.split("\n").length - 1) * 12,
        { size: 20 },
      );
    else {
      const a = assets.find((a) => a.id === i.asset_id);
      contents += `<image x="${b.x}" y="${b.y}" width="${b.w}" height="${b.drawingHeight}" href="data:${a.mime_type};base64,${a.data}"/>`;
    }
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${Math.ceil(layout.width)}" height="${Math.ceil(layout.height)}" viewBox="${layout.x} ${layout.y} ${layout.width} ${layout.height}"><rect x="${layout.x}" y="${layout.y}" width="${layout.width}" height="${layout.height}" fill="white"/>${contents}</svg>`;
  return {
    svg,
    width: Math.ceil(layout.width),
    height: Math.ceil(layout.height),
    warnings: layout.warnings,
  };
}
