/**
 * Replaceable, deterministic layout engine. Input is a normalized view plus
 * measured item boxes and prepared notes; no molecular graphs, SVG, assets,
 * report storage, browser globals or MCP state are needed.
 *
 * Each candidate owns its mutable boxes, paths and labels. Input records are
 * read-only. Output retains item/connection IDs and authored endpoint specs,
 * with positioned boxes, paths, labels, extent and public warning strings.
 * The browser and static exporter consume this same layout result.
 */
import {
  flowLayout,
  cycleLayout,
  edgeGap,
  relaxFlow,
} from "./scheme-placement.mjs";
import { routingContext, routeConnections } from "./scheme-routing.mjs";
import { placeLabels } from "./scheme-labels.mjs";
import { wrapText } from "./scheme-measure.mjs";
import {
  layoutQuality,
  hasRouteCrossings,
  diagnoseRoutes,
  diagnoseOverlaps,
} from "./scheme-diagnostics.mjs";
// Named strategies make bounded refinement explicit without exposing tuning
// controls through the plugin contract. Baseline always remains a candidate.
const BASELINE = {
  relaxCrossings: false,
  reorderLayers: false,
  coordinateFlowPairs: false,
};
const RELAXED = { ...BASELINE, relaxCrossings: true };
const REORDERED = {
  ...RELAXED,
  reorderLayers: true,
  coordinateFlowPairs: true,
};
export function layoutReactionScene(
  scene,
  viewport = { width: 1000, height: 650 },
) {
  const view = scene.view;
  const first = composeScheme(scene, viewport, BASELINE);
  if (
    (view.layout?.kind ?? "flow") !== "flow" ||
    !hasRouteCrossings(first.diagnostics)
  )
    return first.layout;

  // Evaluate actual routed results, not just straight-edge placement estimates.
  // Keep the original arrangement when extra movement does not improve it.
  let best = first;
  const v = view;
  const constrained =
    [...v.items, ...v.groups].some((b) => b.position) ||
    v.connections.some((c) => c.via?.length || c.from.anchor || c.to.anchor);
  for (const strategy of constrained ? [RELAXED] : [RELAXED, REORDERED]) {
    const candidate = composeScheme(scene, viewport, strategy);
    if (layoutQuality(candidate) < layoutQuality(best)) best = candidate;
    if (!hasRouteCrossings(best.diagnostics)) break;
  }
  return best.layout;
}

function composeScheme(scene, viewport, strategy) {
  const v = scene.view,
    boxes = new Map(),
    itemBoxes = new Map(),
    rootFor = new Map(),
    diagnostics = [];
  for (const measured of scene.items) {
    const b = { ...measured, x: 0, y: 0 };
    itemBoxes.set(b.id, b);
    boxes.set(b.id, b);
    rootFor.set(b.id, b.id);
  }
  for (const g of v.groups) {
    const members = g.item_ids.map((id) => itemBoxes.get(id)),
      gap = g.separator === "plus" ? 34 : 22;
    const w = members.reduce((n, b) => n + b.w, 0) + gap * (members.length - 1),
      above = Math.max(...members.map((b) => b.drawingHeight / 2)),
      below = Math.max(...members.map((b) => b.h - b.drawingHeight / 2));
    boxes.set(g.id, {
      id: g.id,
      group: g,
      w,
      h: above + below,
      drawingHeight: above * 2,
      x: 0,
      y: 0,
      members,
      gap,
    });
    g.item_ids.forEach((id) => rootFor.set(id, g.id));
  }
  const roots = [...boxes.values()].filter(
    (b) => b.group || rootFor.get(b.id) === b.id,
  );
  const key = (e) => rootFor.get(e.item) ?? e.group;
  const edges = v.connections.map((c) => ({
    a: key(c.from),
    b: key(c.to),
    connection: c,
  }));
  const kind = v.layout?.kind ?? "flow";
  if (kind === "cycle")
    cycleLayout(roots, edges, v.layout.order, boxes, viewport);
  else if (kind === "rows") {
    let y = 0;
    for (const c of v.connections) {
      const a = boxes.get(key(c.from)),
        b = boxes.get(key(c.to));
      a.x = 0;
      a.y = y;
      b.x = a.w + edgeGap(c);
      b.y = y + a.drawingHeight / 2 - b.drawingHeight / 2;
      y += Math.max(a.h, b.h) + 45;
    }
  } else if (kind === "flow")
    flowLayout(
      roots,
      edges,
      viewport,
      v.layout?.direction === "down",
      strategy.reorderLayers,
      new Map(v.items.map((item, i) => [rootFor.get(item.id), i])),
    );
  for (const b of roots) {
    const p = b.item?.position ?? b.group?.position;
    if (p) [b.x, b.y] = p;
  }
  for (const b of roots.filter((b) => b.group)) {
    let x = b.x;
    for (const member of b.members) {
      member.x = x;
      member.y = b.y + b.drawingHeight / 2 - member.drawingHeight / 2;
      x += member.w + b.gap;
    }
  }

  const context = {
    view: v,
    roots,
    boxes,
    rootFor,
    key,
    ...routingContext(roots, boxes),
  };
  if (kind === "flow") relaxFlow(context, strategy.relaxCrossings);
  const notes = [...scene.notes];
  const connections = routeConnections(
    context,
    notes,
    diagnostics,
    strategy.coordinateFlowPairs,
  );
  diagnoseRoutes(connections, itemBoxes, context.obstacleBoxes, diagnostics);
  placeLabels(connections, roots, diagnostics);
  const xs = roots.flatMap((b) => [b.x, b.x + b.w]),
    ys = roots.flatMap((b) => [b.y, b.y + b.h]);
  for (const c of connections) {
    xs.push(...c.points.map((p) => p[0]));
    ys.push(...c.points.map((p) => p[1]));
    for (const name of ["above", "below"]) {
      if (!c[name].some(Boolean)) continue;
      const b = c.labelBoxes[name];
      xs.push(b.x, b.x + b.w);
      ys.push(b.y, b.y + b.h);
    }
  }
  diagnoseOverlaps(roots, diagnostics);
  const x = Math.min(...xs) - 35,
    y = Math.min(...ys) - 35,
    width = Math.max(...xs) - x + 35,
    height = Math.max(...ys) - y + 35;
  const noteLines = notes.flatMap((n) =>
    wrapText(n, Math.max(450, width - 30), 13),
  );
  const layout = {
    view: v,
    items: [...itemBoxes.values()],
    roots,
    connections,
    x,
    y,
    width: Math.max(width, noteLines.length ? 480 : 0),
    height: height + (noteLines.length ? noteLines.length * 19 + 40 : 0),
    drawingHeight: height,
    noteLines,
    warnings: [...new Set(diagnostics.map((d) => d.message))],
  };
  return { layout, diagnostics };
}
