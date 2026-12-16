import {createMoleculeHighlight} from "./molecule-highlight.mjs";
// Small orthographic ball-and-stick view. Geometry is never inferred in the browser.
const NS = "http://www.w3.org/2000/svg";
const node = (tag, attrs = {}) => {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
};
const colors = {
  H: "#f5f5f4",
  C: "var(--molecule-carbon, #57534e)",
  N: "#2563eb",
  O: "#dc2626",
  F: "#16a34a",
  Cl: "#16a34a",
  Br: "#92400e",
  I: "#7c3aed",
  S: "#eab308",
  P: "#ea580c",
};
export function projectConformer(coordinates, yaw = 0, pitch = 0, zoom = 1) {
  const entries = Object.entries(coordinates);
  const center = [0, 1, 2].map(
    (i) => entries.reduce((v, [, p]) => v + p[i], 0) / entries.length,
  );
  const radius = Math.max(
    0.5,
    ...entries.map(([, p]) => Math.hypot(...p.map((v, i) => v - center[i]))),
  );
  const scale = (85 * zoom) / radius,
    cy = Math.cos(yaw),
    sy = Math.sin(yaw),
    cx = Math.cos(pitch),
    sx = Math.sin(pitch);
  return Object.fromEntries(
    entries.map(([id, p]) => {
      const [a, b, c] = p.map((v, i) => v - center[i]),
        x = cy * a + sy * c,
        z = -sy * a + cy * c;
      return [
        id,
        {
          x: 180 + x * scale,
          y: 110 + (cx * b - sx * z) * scale,
          z: sx * b + cx * z,
          scale,
        },
      ];
    }),
  );
}
export function createConformerDrawing(molecule, { onPick, onSelectMolecule, onRender, orientation = [0.25, -0.2, 1] }) {
  const svg = node("svg", {
    viewBox: "0 0 360 220",
    class: "molecule-drawing molecule-3d",
    role: "group",
    "aria-label": molecule.title + ": 3D molecule, drag to rotate; double-click an atom for the whole molecule; Shift-click atoms to add or remove",
  });
  let [yaw, pitch, zoom] = orientation;
  let
    drag = null,
    clickedAtom = null,
    frame = 0,
    disposed = false;
  const ids = molecule.geometry.coordinates;
  function draw() {
    frame = 0;
    if (disposed) return;
    const projected = projectConformer(ids, yaw, pitch, zoom),
      items = [];
    for (const bond of molecule.bonds) {
      const [a, b] = bond.atoms.map((id) => projected[id]);
      const g = node("g");
      const count =
        bond.order === "triple" ? 3 : bond.order === "double" ? 2 : 1;
      const len = Math.hypot(b.x - a.x, b.y - a.y) || 1,
        dx = -(b.y - a.y) / len,
        dy = (b.x - a.x) / len;
      for (let i = 0; i < count; i++) {
        const offset = (i - (count - 1) / 2) * 4;
        g.append(
          node("line", {
            x1: a.x + dx * offset,
            y1: a.y + dy * offset,
            x2: b.x + dx * offset,
            y2: b.y + dy * offset,
            "pointer-events": "none",
            stroke: "var(--molecule-muted, #78716c)",
            "stroke-width": count === 1 ? 3 : 1.8,
            "stroke-linecap": "round",
            ...(bond.order === "aromatic" ? { "stroke-dasharray": "5 3" } : {}),
          }),
        );
      }
      items.push({ z: (a.z + b.z) / 2 - 0.01, element: g });
    }
    for (const atom of molecule.atoms) {
      const p = projected[atom.id],
        r = atom.element === "H" ? 4.2 : 6.2;
      const g = node("g");
      g.append(
        node("circle", {
          cx: p.x,
          cy: p.y,
          r,
          "pointer-events": "none",
          fill: colors[atom.element] || "#0f766e",
          stroke: "var(--molecule-muted, #57534e)",
          "stroke-width": 0.6,
        }),
      );
      g.append(
        node("circle", {
          cx: p.x - 1.4,
          cy: p.y - 1.6,
          r: r * 0.32,
          "pointer-events": "none",
          fill: "#ffffff",
          opacity: 0.45,
        }),
      );
      const hit = node("circle", {
        cx: p.x,
        cy: p.y,
        r: Math.max(r + 3, 9),
        class: "atom-target",
        tabindex: 0,
        role: "button",
        "data-molecule-id": molecule.id,
        "data-atom-id": atom.id,
        "aria-label": `${molecule.title}: ${atom.element} ${atom.id}`,
      });
      const title = node("title");
      title.textContent = `${atom.element} ${atom.id} · Double-click for the whole molecule`;
      hit.append(title);
      hit.onkeydown = (e) => {
        if (["Enter", " "].includes(e.key)) {
          e.preventDefault();
          onPick(atom.id, e.shiftKey);
        }
      };
      g.append(hit);
      items.push({ z: p.z, element: g });
    }
    svg.replaceChildren(
      createMoleculeHighlight(molecule.atoms.map(atom => ({id: atom.id, ...projected[atom.id]})), molecule.bonds),
      ...items.sort((a, b) => a.z - b.z).map((x) => x.element),
    );
    onRender?.();
  }
  function schedule() {
    if (!frame) frame = requestAnimationFrame(draw);
  }
  svg.onpointerdown = (e) => {
    if (e.button !== 0) return;
    e.stopPropagation();
    clickedAtom = null;
    svg.setPointerCapture(e.pointerId);
    drag = {
      x: e.clientX,
      y: e.clientY,
      startX: e.clientX,
      startY: e.clientY,
      atom: e.target.dataset.atomId,
      additive: e.shiftKey,
      moved: false,
    };
  };
  svg.onpointermove = (e) => {
    if (!drag) return;
    e.stopPropagation();
    const dx = e.clientX - drag.x,
      dy = e.clientY - drag.y;
    drag.moved ||=
      Math.hypot(e.clientX - drag.startX, e.clientY - drag.startY) > 3;
    if (drag.moved) {
      yaw += dx * 0.012;
      // Screen y increases downward; front-facing atoms should follow the drag.
      pitch -= dy * 0.012;
      schedule();
    }
    drag.x = e.clientX;
    drag.y = e.clientY;
  };
  svg.onpointerup = (e) => {
    if (!drag) return;
    e.stopPropagation();
    const old = drag;
    drag = null;
    if (svg.hasPointerCapture(e.pointerId))
      svg.releasePointerCapture(e.pointerId);
    if (!old.moved) {
      clickedAtom = old.atom;
      onPick(old.atom, old.additive);
    }
  };
  svg.ondblclick = (e) => {
    if (!clickedAtom) return;
    e.preventDefault();
    onSelectMolecule?.(e.shiftKey);
  };
  svg.onpointercancel = () => {
    clickedAtom = null;
    drag = null;
  };
  svg.onwheel = (e) => {
    e.preventDefault();
    e.stopPropagation();
    zoom = Math.max(0.3, Math.min(4, zoom * Math.exp(-e.deltaY * 0.001)));
    schedule();
  };
  draw();
  return {
    element: svg,
    fit() {
      [yaw, pitch, zoom] = orientation;
      draw();
    },
    destroy() {
      disposed = true;
      cancelAnimationFrame(frame);
    },
  };
}
