// Internal diagnostic codes drive candidate selection. Public warning wording
// remains compatible, but changing prose cannot change the layout.
import {
  samplePath as sampledPath,
  pathLength,
  pathsCross,
  routeHits,
} from "./scheme-geometry.mjs";
const WEIGHTS = Object.freeze({
  item_intersection: 1000000,
  item_overlap: 1000000,
  route_crossing: 10000,
  crowded_label: 500,
});
export const hasRouteCrossings = (diagnostics) =>
  diagnostics.some((d) => d.code === "route_crossing");
export function layoutQuality({ layout, diagnostics }) {
  return (
    diagnostics.reduce((sum, d) => sum + (WEIGHTS[d.code] ?? 0), 0) +
    layout.connections.reduce(
      (sum, c) => sum + pathLength(sampledPath(c.points)),
      0,
    ) *
      0.02 +
    Math.sqrt(layout.width * layout.height) * 0.1
  );
}
export function diagnoseRoutes(
  connections,
  itemBoxes,
  obstacleBoxes,
  diagnostics,
) {
  const paths = new Map(connections.map((c) => [c, sampledPath(c.points)]));
  for (const [i, c] of connections.entries()) {
    if (pathLength(paths.get(c)) < 1)
      diagnostics.push({
        code: "zero_length",
        message: `${c.id}: route has no visible length; use distinct endpoints or an explicit loop route.`,
      });
    const hits = routeHits(c.points, obstacleBoxes(c));
    if (hits.length)
      diagnostics.push({
        code: "item_intersection",
        message: `${c.id}: route intersects item(s): ${hits.map((b) => b.id).join(", ")}.`,
      });
    for (const other of connections.slice(0, i))
      if (pathsCross(paths.get(c), paths.get(other)))
        diagnostics.push({
          code: "route_crossing",
          message: `Routes cross or overlap: ${other.id}, ${c.id}.`,
        });
  }
  for (const b of itemBoxes.values())
    if (b.item.kind === "text") {
      const lines = b.item.text.split("\n");
      if (
        lines.length * 24 > b.drawingHeight ||
        Math.max(...lines.map((s) => s.length * 10)) > b.w
      )
        diagnostics.push({
          code: "text_overflow",
          message: `${b.id}: text exceeds its drawing box.`,
        });
    }
}
export function diagnoseOverlaps(roots, diagnostics) {
  for (let i = 0; i < roots.length; i++)
    for (let j = i + 1; j < roots.length; j++) {
      const a = roots[i],
        b = roots[j];
      if (
        a.x < b.x + b.w &&
        a.x + a.w > b.x &&
        a.y < b.y + b.h &&
        a.y + a.h > b.y
      )
        diagnostics.push({
          code: "item_overlap",
          message: `Items/groups overlap: ${a.id}, ${b.id}.`,
        });
    }
}
