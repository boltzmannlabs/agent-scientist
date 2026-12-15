// Label placement follows routed geometry; it never changes the routes.
import {
  samplePath as sampledPath,
  pathAt,
  pathHits,
  overlaps,
} from "./scheme-geometry.mjs";
export function placeLabels(connections, roots, diagnostics) {
  // Routes are fixed before labels are placed. Sample each route once, then use
  // the same geometry for every collision check and candidate label position.
  const occupied = [...roots];
  const paths = new Map(connections.map((c) => [c, sampledPath(c.points)]));
  for (const c of connections)
    for (const name of ["above", "below"]) {
      const lines = c[name];
      if (!lines.some(Boolean)) continue;
      const w = Math.max(...lines.map((l) => l.length * 7.2)) + 12;
      const h = lines.length * 16 + 4;
      const path = paths.get(c),
        sign = name === "above" ? 1 : -1;
      let best;
      // Prefer the requested side and midpoint, moving only as far as necessary.
      for (const side of [sign, -sign])
        for (const fraction of [0.5, 0.35, 0.65, 0.2, 0.8, 0.1, 0.9])
          for (const distance of [10, 20, 32, 48, 68, 90, 120, 160]) {
            const {
              point: mid,
              tangent: [dx, dy],
            } = pathAt(path, fraction);
            const len = Math.hypot(dx, dy) || 1;
            let normal = [dy / len, -dx / len];
            if (c.arc) {
              if (
                normal[0] * (mid[0] - c.arc.center[0]) +
                  normal[1] * (mid[1] - c.arc.center[1]) <
                0
              )
                normal = normal.map((n) => -n);
            } else if (normal[1] > 0) normal = normal.map((n) => -n);
            const offset =
              (Math.abs(normal[0]) * w) / 2 +
              (Math.abs(normal[1]) * h) / 2 +
              distance;
            const box = {
              x: mid[0] + normal[0] * offset * side - w / 2,
              y: mid[1] + normal[1] * offset * side - h / 2,
              w,
              h,
            };
            const collisions = occupied.filter((b) =>
              overlaps(box, b, 5),
            ).length;
            const crossings = connections.filter((other) =>
              pathHits(paths.get(other), {
                x: box.x - 5,
                y: box.y - 5,
                w: box.w + 10,
                h: box.h + 10,
              }),
            ).length;
            const cost =
              collisions * 10000 +
              crossings * 2000 +
              distance * 3 +
              Math.abs(fraction - 0.5) * 40 +
              (side === sign ? 0 : 36);
            if (!best || cost < best.cost)
              best = { box, cost, collisions, crossings };
          }
      c.labelPositions[name] = [best.box.x + w / 2, best.box.y + 13];
      (c.labelBoxes ??= {})[name] = best.box;
      occupied.push(best.box);
      if (best.collisions || best.crossings)
        diagnostics.push({
          code: "crowded_label",
          message: `${c.id}: ${name} label needs more space.`,
        });
    }
}
