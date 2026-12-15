// Node placement mutates only candidate-owned boxes. Authored records are read-only.
import {
  overlaps,
  extent,
  fitScore,
  segmentHits,
  routeHits,
  pathsCross,
  pathLength,
  distance,
} from "./scheme-geometry.mjs";
import { wrapText } from "./scheme-measure.mjs";
const MAX_ORDERING_VERTICES = 2000;
const LAYER_SWEEPS = 8;
const RELAXATION_PASSES = 2;

export const edgeGap = (c) => {
  const widths = ["above", "below"].map((k) =>
    Math.max(
      ...wrapText((c[k] ?? "").length > 85 ? "[1]" : (c[k] ?? ""), 110, 12).map(
        (s) => s.length * 6.6,
      ),
    ),
  );
  return Math.max(76, Math.min(146, Math.max(...widths) + 38));
};
function packComponents(components, viewport, edges) {
  if (components.length < 2) return;
  const bounds = components.map(extent),
    minWidth = Math.max(...bounds.map((b) => b.w)),
    maxWidth = bounds.reduce((sum, b) => sum + b.w + 70, 0);
  let best;
  for (let step = 0; step <= 16; step++) {
    const limit = minWidth + ((maxWidth - minWidth) * step) / 16,
      positions = [];
    let x = 0,
      y = 0,
      rowHeight = 0;
    for (const b of bounds) {
      if (x && x + b.w > limit) {
        x = 0;
        y += rowHeight + 80;
        rowHeight = 0;
      }
      positions.push({ x: x - b.x, y: y - b.y });
      x += b.w + 70;
      rowHeight = Math.max(rowHeight, b.h);
    }
    const score = fitScore(
      components.flatMap((bs, i) =>
        bs.map((b) => ({
          ...b,
          x: b.x + positions[i].x,
          y: b.y + positions[i].y,
        })),
      ),
      viewport,
    );
    if (!best || score > best.score) best = { score, positions };
  }
  // Small disconnected legends can occupy clear space beside a branch rather
  // than forcing another full-width row. Do not cover nodes or their connectors.
  const packed = [],
    offsets = [];
  for (const nodes of components) {
    const bounds = extent(nodes),
      area = packed.length ? extent(packed) : { x: 0, y: 0, w: 0, h: 0 };
    const xs = [area.x, ...packed.map((b) => b.x + b.w + 45)],
      ys = [area.y, ...packed.map((b) => b.y + b.h + 55)];
    let choice;
    const byId = new Map(packed.map((b) => [b.id, b]));
    for (const x of xs)
      for (const y of ys) {
        const box = { x, y, w: bounds.w, h: bounds.h };
        if (packed.some((b) => overlaps(box, b, 24))) continue;
        if (
          edges.some((e) => {
            const a = byId.get(e.a),
              b = byId.get(e.b);
            return (
              a &&
              b &&
              segmentHits(
                [a.x + a.w / 2, a.y + a.drawingHeight / 2],
                [b.x + b.w / 2, b.y + b.drawingHeight / 2],
                box,
                25,
              )
            );
          })
        )
          continue;
        const score = fitScore([...packed, box], viewport);
        if (!choice || score > choice.score)
          choice = { x: x - bounds.x, y: y - bounds.y, score };
      }
    if (!choice) {
      choice = { x: area.x - bounds.x, y: area.y + area.h + 80 - bounds.y };
    }
    offsets.push(choice);
    packed.push(
      ...nodes.map((b) => ({ ...b, x: b.x + choice.x, y: b.y + choice.y })),
    );
  }
  const score = fitScore(packed, viewport);
  if (score > best.score) best = { score, positions: offsets };
  components.forEach((bs, i) =>
    bs.forEach((b) => {
      b.x += best.positions[i].x;
      b.y += best.positions[i].y;
    }),
  );
}
// Long edges participate in every layer they cross, through temporary ordering
// vertices. These are layout-only: no authored item or connection is changed.
function sweepLayers(nodes, links, rank) {
  const layers = Array.from(
      { length: Math.max(...rank.values()) + 1 },
      () => [],
    ),
    segments = [];
  for (const b of nodes) layers[rank.get(b.id)].push(b.id);
  let serial = 0;
  for (const e of links) {
    let a = e.a,
      b = e.b;
    if (rank.get(a) > rank.get(b)) [a, b] = [b, a];
    const start = rank.get(a),
      end = rank.get(b);
    if (start === end) continue;
    // Bound work on unusually large inputs without excluding any real edge.
    if (serial + end - start > MAX_ORDERING_VERTICES) return null;
    for (let r = start + 1; r < end; r++) {
      const next = Symbol(serial++);
      layers[r].push(next);
      segments.push({ a, b: next, r: r - 1 });
      a = next;
    }
    segments.push({ a, b, r: end - 1 });
  }
  const positions = () =>
    new Map(layers.flatMap((layer) => layer.map((id, i) => [id, i])));
  const crossings = () => {
    const p = positions();
    let count = 0;
    for (let r = 0; r < layers.length - 1; r++) {
      const edges = segments.filter((e) => e.r === r);
      for (let i = 0; i < edges.length; i++)
        for (let j = 0; j < i; j++) {
          const a = edges[i],
            b = edges[j];
          if ((p.get(a.a) - p.get(b.a)) * (p.get(a.b) - p.get(b.b)) < 0)
            count++;
        }
    }
    return count;
  };
  let best = layers.map((l) => [...l]),
    bestCost = crossings();
  for (let pass = 0; pass < LAYER_SWEEPS; pass++) {
    const forward = pass % 2 === 0;
    for (let step = 0; step < layers.length; step++) {
      const r = forward ? step : layers.length - 1 - step,
        p = positions();
      const bary = (id) => {
        const neighbors = segments
          .filter((e) => (forward ? e.b === id : e.a === id))
          .map((e) => p.get(forward ? e.a : e.b));
        return neighbors.length
          ? neighbors.reduce((a, b) => a + b, 0) / neighbors.length
          : p.get(id);
      };
      const weights = new Map(layers[r].map((id) => [id, bary(id)]));
      layers[r].sort((a, b) => weights.get(a) - weights.get(b));
    }
    const score = crossings();
    if (score < bestCost) {
      bestCost = score;
      best = layers.map((l) => [...l]);
    }
  }
  return new Map(best.flatMap((layer) => layer.map((id, i) => [id, i])));
}
export function flowLayout(
  roots,
  edges,
  viewport,
  down,
  reorderLayers = false,
  authoredOrder = new Map(),
) {
  const byId = new Map(roots.map((b) => [b.id, b])),
    remaining = new Set(byId.keys()),
    components = [];
  while (remaining.size) {
    const ids = new Set(),
      queue = [remaining.values().next().value];
    while (queue.length) {
      const id = queue.shift();
      if (!remaining.delete(id)) continue;
      ids.add(id);
      for (const e of edges) {
        if (e.a === id) queue.push(e.b);
        if (e.b === id) queue.push(e.a);
      }
    }
    components.push(roots.filter((b) => ids.has(b.id)));
  }
  for (const component of components) {
    const nodes = reorderLayers
      ? [...component].sort(
          (a, b) => authoredOrder.get(a.id) - authoredOrder.get(b.id),
        )
      : component;
    const ids = new Set(nodes.map((b) => b.id)),
      links = edges.filter((e) => ids.has(e.a) && e.a !== e.b);
    // Back edges remain visible, but do not force every node into a separate rank.
    const seen = new Set(),
      active = new Set(),
      forward = [];
    function visit(id) {
      seen.add(id);
      active.add(id);
      for (const e of links.filter((e) => e.a === id)) {
        if (active.has(e.b)) continue;
        forward.push(e);
        if (!seen.has(e.b)) visit(e.b);
      }
      active.delete(id);
    }
    for (const b of [...nodes].sort(
      (a, b) =>
        links.filter((e) => e.b === a.id).length -
        links.filter((e) => e.b === b.id).length,
    ))
      if (!seen.has(b.id)) visit(b.id);
    if (reorderLayers) {
      // Peel sources/sinks, then break cycles at the strongest outgoing balance.
      // DFS alone can turn a single return edge into a long, misleading spine.
      const pending = new Set(nodes.map((b) => b.id)),
        left = [],
        right = [];
      while (pending.size) {
        const degree = (id) => [
          links.filter((e) => e.b === id && pending.has(e.a)).length,
          links.filter((e) => e.a === id && pending.has(e.b)).length,
        ];
        const ids = [...pending],
          sink = ids.find((id) => degree(id)[1] === 0),
          source = ids.find((id) => degree(id)[0] === 0);
        if (sink !== undefined) {
          right.unshift(sink);
          pending.delete(sink);
        } else if (source !== undefined) {
          left.push(source);
          pending.delete(source);
        } else {
          const id = ids.sort((a, b) => {
            const x = degree(a),
              y = degree(b);
            return y[1] - y[0] - (x[1] - x[0]);
          })[0];
          left.push(id);
          pending.delete(id);
        }
      }
      const order = new Map([...left, ...right].map((id, i) => [id, i]));
      forward.splice(
        0,
        forward.length,
        ...links.filter((e) => order.get(e.a) < order.get(e.b)),
      );
    }
    const incoming = new Map(
        nodes.map((b) => [b.id, forward.filter((e) => e.b === b.id).length]),
      ),
      rank = new Map(nodes.map((b) => [b.id, 0]));
    const queue = nodes.filter((b) => !incoming.get(b.id)).map((b) => b.id),
      ordered = [];
    while (queue.length) {
      const a = queue.shift();
      ordered.push(a);
      for (const e of forward.filter((e) => e.a === a)) {
        rank.set(e.b, Math.max(rank.get(e.b), rank.get(a) + 1));
        incoming.set(e.b, incoming.get(e.b) - 1);
        if (!incoming.get(e.b)) queue.push(e.b);
      }
    }
    const swept = reorderLayers ? sweepLayers(nodes, links, rank) : null;
    const chain =
      nodes.length > 2 &&
      links.length === nodes.length - 1 &&
      nodes.every(
        (b) =>
          links.filter((e) => e.a === b.id).length <= 1 &&
          links.filter((e) => e.b === b.id).length <= 1,
      );
    if (chain && !down) {
      const sequence = ordered.map((id) => byId.get(id)),
        gap = Math.max(...links.map((e) => edgeGap(e.connection))),
        colW = Math.max(...nodes.map((b) => b.w)),
        rowH = Math.max(...nodes.map((b) => b.h));
      let best;
      for (
        let columns = components.length > 1 ? nodes.length : 1;
        columns <= nodes.length;
        columns++
      ) {
        const positions = sequence.map((b, i) => {
          const row = Math.floor(i / columns),
            col = row % 2 ? columns - 1 - (i % columns) : i % columns;
          return {
            ...b,
            x: col * (colW + gap) + (colW - b.w) / 2,
            y:
              row * (rowH + 85) +
              (Math.max(...nodes.map((n) => n.drawingHeight)) -
                b.drawingHeight) /
                2,
          };
        });
        const score = fitScore(positions, viewport);
        if (!best || score > best.score * 1.01) best = { positions, score };
      }
      sequence.forEach((b, i) => {
        b.x = best.positions[i].x;
        b.y = best.positions[i].y;
      });
    } else {
      let x = 0;
      for (let r = 0; r <= Math.max(...rank.values()); r++) {
        const column = nodes.filter((b) => rank.get(b.id) === r);
        // A barycentric pass reduces crossings while preserving stable tie order.
        const bary = (b) => {
          const parents = forward
            .filter((e) => e.b === b.id)
            .map((e) => byId.get(e.a));
          return parents.length
            ? parents.reduce(
                (s, p) => s + (down ? p.x + p.w / 2 : p.y + p.h / 2),
                0,
              ) / parents.length
            : 0;
        };
        column.sort((a, b) =>
          swept ? swept.get(a.id) - swept.get(b.id) : bary(a) - bary(b),
        );
        const rowGap = reorderLayers ? 90 : 40;
        const span =
          column.reduce((n, b) => n + (down ? b.w : b.h), 0) +
          rowGap * Math.max(0, column.length - 1);
        let y = -span / 2;
        for (const b of column) {
          if (down) {
            b.x = y;
            b.y = x;
            y += b.w + rowGap;
          } else {
            b.x = x;
            b.y = y;
            y += b.h + rowGap;
          }
        }
        if (r > 0) {
          let previous = -Infinity;
          for (const b of column) {
            const parents = forward
              .filter((e) => e.b === b.id)
              .map((e) => byId.get(e.a));
            if (!parents.length) continue;
            const desired =
              parents.reduce(
                (s, p) =>
                  s + (down ? p.x + p.w / 2 : p.y + p.drawingHeight / 2),
                0,
              ) /
                parents.length -
              (down ? b.w : b.drawingHeight) / 2;
            const value = Math.max(previous, desired);
            if (down) b.x = value;
            else b.y = value;
            previous = value + (down ? b.w : b.h) + rowGap;
          }
          // Fan-out nodes stay centered on their shared parent.
          const parents = new Set(
            column.flatMap((b) =>
              forward.filter((e) => e.b === b.id).map((e) => e.a),
            ),
          );
          if (column.length > 1 && parents.size === 1) {
            const p = byId.get([...parents][0]),
              first = column[0],
              last = column.at(-1),
              mid = down
                ? (first.x + last.x + last.w) / 2
                : (first.y + last.y + last.h) / 2,
              offset = (down ? p.x + p.w / 2 : p.y + p.drawingHeight / 2) - mid;
            column.forEach((b) => {
              if (down) b.x += offset;
              else b.y += offset;
            });
          }
        }
        const gap = Math.max(
          76,
          ...forward
            .filter((e) => rank.get(e.a) === r)
            .map((e) => edgeGap(e.connection)),
        );
        x += Math.max(0, ...column.map((b) => (down ? b.h : b.w))) + gap;
      }
    }
  }
  packComponents(components, viewport, edges);
}
export function cycleLayout(roots, edges, order, boxes, viewport) {
  const ring = order.map((id) => boxes.get(id));
  const inset = roots.find(
    (b) =>
      !order.includes(b.id) && !edges.some((e) => e.a === b.id || e.b === b.id),
  );
  let placement;
  // One circle is the construction geometry for both nodes and arrow shafts.
  const maxRadius = Math.max(
    1000,
    2 * Math.max(inset?.w ?? 0, inset?.h ?? 0),
    ring.reduce((sum, b) => sum + Math.max(b.w, b.h) + 100, 0) / Math.PI,
    3 * Math.max(...ring.map((b) => Math.max(b.w, b.h))),
  );
  for (let step = 0; step <= 48; step++) {
    const radius = 100 + ((maxRadius - 100) * step) / 48;
    const positions = ring.map((b, i) => {
      const a = -Math.PI / 2 + (i * 2 * Math.PI) / ring.length;
      return {
        ...b,
        x: Math.cos(a) * radius - b.w / 2,
        y: Math.sin(a) * radius - b.drawingHeight / 2,
        cycleAngle: a,
        cycleRadius: radius,
      };
    });
    if (
      positions.some((a, i) =>
        positions.slice(i + 1).some((b) => overlaps(a, b, 90)),
      )
    )
      continue;
    const middle = inset
      ? { ...inset, x: -inset.w / 2, y: -inset.h / 2 }
      : null;
    if (
      middle &&
      (Math.hypot(middle.w / 2, middle.h / 2) + 28 > radius ||
        positions.some((b) => overlaps(middle, b, 28)))
    )
      continue;
    placement = { positions, middle };
    break;
  }
  ring.forEach((b, i) => {
    Object.assign(b, {
      x: placement.positions[i].x,
      y: placement.positions[i].y,
      cycleAngle: placement.positions[i].cycleAngle,
      cycleRadius: placement.positions[i].cycleRadius,
    });
  });
  const placed = [...ring];
  if (inset) {
    inset.x = placement.middle.x;
    inset.y = placement.middle.y;
    placed.push(inset);
  }
  // Place the connected branches breadth-first from the ring. Keep their full
  // boxes outside its reserved disk, rather than placing them on the arc gaps.
  const pending = roots.filter((b) => !order.includes(b.id) && b !== inset);
  while (pending.length) {
    const index = pending.findIndex((b) =>
      edges.some(
        (e) =>
          (e.a === b.id && placed.some((p) => p.id === e.b)) ||
          (e.b === b.id && placed.some((p) => p.id === e.a)),
      ),
    );
    const b = pending.splice(Math.max(0, index), 1)[0];
    const neighbors = edges
      .flatMap((e) => (e.a === b.id ? [e.b] : e.b === b.id ? [e.a] : []))
      .map((id) => placed.find((p) => p.id === id))
      .filter(Boolean);
    const source = neighbors[0],
      bounds = extent(placed);
    if (!source) {
      b.x = bounds.x + bounds.w + 100;
      b.y = bounds.y;
      placed.push(b);
      continue;
    }
    const sc = [source.x + source.w / 2, source.y + source.drawingHeight / 2];
    const angle = Math.atan2(sc[1], sc[0]),
      candidates = [];
    for (const gap of [100, 160, 240])
      for (const offset of [
        0,
        -Math.PI / 4,
        Math.PI / 4,
        -Math.PI / 2,
        Math.PI / 2,
        Math.PI,
      ]) {
        const dx = Math.cos(angle + offset),
          dy = Math.sin(angle + offset);
        const reach =
          gap +
          (Math.abs(dx) * (source.w + b.w)) / 2 +
          (Math.abs(dy) * (source.h + b.h)) / 2;
        const box = {
          ...b,
          x: sc[0] + dx * reach - b.w / 2,
          y: sc[1] + dy * reach - b.h / 2,
        };
        const nearest = [
          Math.max(box.x, Math.min(0, box.x + box.w)),
          Math.max(box.y, Math.min(0, box.y + box.h)),
        ];
        if (
          Math.hypot(...nearest) < ring[0].cycleRadius + 45 ||
          placed.some((p) => overlaps(box, p, 35))
        )
          continue;
        const bc = [box.x + b.w / 2, box.y + b.drawingHeight / 2];
        const blocked = neighbors.reduce(
          (sum, p) =>
            sum +
            placed.filter(
              (o) =>
                o !== p &&
                segmentHits(
                  [p.x + p.w / 2, p.y + p.drawingHeight / 2],
                  bc,
                  o,
                  15,
                ),
            ).length,
          0,
        );
        candidates.push({
          box,
          cost:
            blocked * 100000 +
            neighbors.reduce(
              (sum, p) =>
                sum + distance([p.x + p.w / 2, p.y + p.drawingHeight / 2], bc),
              0,
            ) +
            Math.abs(offset) * 15,
        });
      }
    const chosen = candidates.sort((a, b) => a.cost - b.cost)[0]?.box ?? {
      x: bounds.x + bounds.w + 100,
      y: bounds.y,
    };
    b.x = chosen.x;
    b.y = chosen.y;
    placed.push(b);
  }
}

export function relaxFlow(
  { view: v, roots, boxes, rootFor, key, center, endpoint, obstacleBoxes },
  refine,
) {
  // A skipped rank can place an unrelated branch on a long forward edge.
  // Relax the cross-axis positions before accepting a detour.
  const straight = (c) => [
    endpoint(c.from, center(boxes.get(c.to.item ?? c.to.group))),
    endpoint(c.to, center(boxes.get(c.from.item ?? c.from.group))),
  ];
  const forward = v.connections.filter((c) => {
    const a = boxes.get(key(c.from)),
      b = boxes.get(key(c.to));
    return v.layout?.direction === "down" ? b.y > a.y : b.x > a.x;
  });
  const blocked = () =>
    forward.flatMap((c) => routeHits(straight(c), obstacleBoxes(c)));
  const initial = new Map(roots.map((b) => [b.id, { x: b.x, y: b.y }]));
  const cost = () => {
    const paths = forward.map(straight);
    let crossings = 0;
    for (let i = 0; i < paths.length; i++)
      for (let j = 0; j < i; j++)
        if (pathsCross(paths[i], paths[j])) crossings++;
    return (
      blocked().length * 100000 +
      crossings * 1000 +
      paths.reduce((sum, p) => sum + pathLength(p), 0) +
      roots.reduce(
        (sum, b) =>
          sum +
          distance([b.x, b.y], [initial.get(b.id).x, initial.get(b.id).y]) * 2,
        0,
      )
    );
  };
  const axis = v.layout?.direction === "down" ? "x" : "y",
    primary = axis === "x" ? "y" : "x";
  const fixed = (b) =>
    (b.item?.position ?? b.group?.position) ||
    v.connections.some(
      (c) =>
        (c.via?.length || c.from.anchor || c.to.anchor) &&
        (key(c.from) === b.id || key(c.to) === b.id),
    );
  const move = (b, value) => {
    const delta = value - b[axis];
    b[axis] = value;
    for (const m of b.members ?? []) m[axis] += delta;
  };
  for (let pass = 0; pass < RELAXATION_PASSES; pass++) {
    const ids = new Set(blocked().map((b) => rootFor.get(b.id) ?? b.id));
    let changed = false;
    const paths = forward.map(straight);
    if (refine)
      for (let i = 0; i < paths.length; i++)
        for (let j = 0; j < i; j++)
          if (pathsCross(paths[i], paths[j]))
            for (const c of [forward[i], forward[j]]) {
              ids.add(key(c.from));
              ids.add(key(c.to));
            }
    // Swap peers within a rank before adding more detours or canvas area.
    if (refine)
      for (let i = 0; i < roots.length; i++)
        for (let j = 0; j < i; j++) {
          const a = roots[i],
            b = roots[j];
          if (
            fixed(a) ||
            fixed(b) ||
            (!ids.has(a.id) && !ids.has(b.id)) ||
            Math.abs(a[primary] - b[primary]) > 1
          )
            continue;
          const av = a[axis],
            bv = b[axis],
            before = cost();
          move(a, bv);
          move(b, av);
          const collision = roots.some(
            (o) =>
              (o !== a && overlaps(a, o, 35)) ||
              (o !== b && overlaps(b, o, 35)),
          );
          if (!collision && cost() < before) changed = true;
          else {
            move(a, av);
            move(b, bv);
          }
        }
    for (const b of roots.filter((b) => ids.has(b.id) && !fixed(b))) {
      const old = b[axis];
      let best = old,
        bestCost = cost();
      for (const delta of refine
        ? [-60, 60, -120, 120, -180, 180, -300, 300]
        : [-60, 60, -120, 120, -180, 180]) {
        move(b, initial.get(b.id)[axis] + delta);
        if (!roots.some((o) => o !== b && overlaps(b, o, 35))) {
          const score = cost();
          if (score < bestCost) {
            best = b[axis];
            bestCost = score;
          }
        }
      }
      move(b, best);
      changed ||= best !== old;
    }
    if (!changed) break;
  }
}
