// Route only candidate-owned boxes and connections. No molecule, report or MCP access.
import {
  samplePath as sampledPath,
  routeHits,
  pathHits,
  pathLength,
  pathsCross,
  pathAt,
  visibilityRoute,
  distance,
  extent,
  arcPoint,
} from "./scheme-geometry.mjs";
import { wrapText } from "./scheme-measure.mjs";

const MAX_ROUTING_PASSES = 3;
const MAX_PAIR_RETRIES = 8;

export function routingContext(roots, boxes) {
  const center = (b) => [b.x + b.w / 2, b.y + b.drawingHeight / 2];
  const endpoint = (e, toward) => {
    const b = boxes.get(e.item ?? e.group);
    if (e.anchor)
      return [b.x + b.w * e.anchor[0], b.y + b.drawingHeight * e.anchor[1]];
    const c = center(b),
      dx = toward[0] - c[0],
      dy = toward[1] - c[1];
    const vertical = dy > 0 ? b.h - b.drawingHeight / 2 : b.drawingHeight / 2;
    const k =
      1 /
      Math.max(
        Math.abs(dx) / (b.w / 2 + 12),
        Math.abs(dy) / (vertical + 12),
        1e-6,
      );
    return [c[0] + dx * k, c[1] + dy * k];
  };
  const obstacleBoxes = (c) =>
    roots.flatMap((b) => {
      const groupEndpoint = [c.from.group, c.to.group].includes(b.id);
      if (groupEndpoint) return [];
      const items = (b.members ?? [b]).filter(
        (i) => ![c.from.item, c.to.item].includes(i.id),
      );
      const separators =
        b.group?.separator === "plus"
          ? b.members.slice(1).map((i) => ({
              id: `${b.id} separator`,
              x: i.x - b.gap / 2 - 7,
              y: b.y + b.drawingHeight / 2 - 10,
              w: 14,
              h: 22,
            }))
          : [];
      return [...items, ...separators];
    });
  return { center, endpoint, obstacleBoxes };
}
function cycleArc(a, b) {
  const tau = 2 * Math.PI;
  let delta = (((b.cycleAngle - a.cycleAngle) % tau) + tau) % tau;
  if (delta > Math.PI + 1e-8) delta -= tau;
  if (Math.abs(delta) < 1e-8) return null;
  const arc = {
    center: [0, 0],
    radius: a.cycleRadius,
    startAngle: a.cycleAngle,
    endAngle: a.cycleAngle + delta,
  };
  const inside = (p, box) =>
    p[0] > box.x - 18 &&
    p[0] < box.x + box.w + 18 &&
    p[1] > box.y - 18 &&
    p[1] < box.y + box.h + 18;
  let start = 0,
    end = 1;
  for (let i = 0; i <= 256; i++) {
    const t = i / 256;
    if (!inside(arcPoint(arc, t), a)) {
      start = t;
      break;
    }
  }
  for (let i = 256; i >= 0; i--) {
    const t = i / 256;
    if (!inside(arcPoint(arc, t), b)) {
      end = t;
      break;
    }
  }
  if (end <= start) return null;
  return {
    ...arc,
    startAngle: a.cycleAngle + delta * start,
    endAngle: a.cycleAngle + delta * end,
  };
}

export function routeConnections(
  { view: v, roots, boxes, key, center, endpoint, obstacleBoxes },
  notes,
  diagnostics,
  coordinateFlowPairs,
) {
  const kind = v.layout?.kind ?? "flow";
  const connections = v.connections.map((c) => {
    const ac = center(boxes.get(c.from.item ?? c.from.group)),
      bc = center(boxes.get(c.to.item ?? c.to.group));
    const fromBox = boxes.get(key(c.from)),
      toBox = boxes.get(key(c.to));
    const positioned = (b) => b.item?.position ?? b.group?.position;
    const via = c.via?.length ? c.via : undefined;
    // A member endpoint must retain its own boundary, not inherit the ring group.
    const rootEndpoints =
      (c.from.item ?? c.from.group) === fromBox.id &&
      (c.to.item ?? c.to.group) === toBox.id;
    const ring = v.layout?.order ?? [];
    const separation = Math.abs(
      ring.indexOf(fromBox.id) - ring.indexOf(toBox.id),
    );
    const adjacent =
      ring.includes(fromBox.id) &&
      ring.includes(toBox.id) &&
      (separation === 1 || separation === ring.length - 1);
    const arc =
      kind === "cycle" &&
      adjacent &&
      rootEndpoints &&
      !via &&
      !c.from.anchor &&
      !c.to.anchor &&
      !positioned(fromBox) &&
      !positioned(toBox) &&
      fromBox.cycleRadius &&
      toBox.cycleRadius
        ? cycleArc(fromBox, toBox)
        : null;
    let start = endpoint(c.from, via?.[0] ?? bc),
      end = endpoint(c.to, via?.at(-1) ?? ac),
      points = arc
        ? Array.from({ length: 49 }, (_, i) => arcPoint(arc, i / 48))
        : [start, ...(via ?? []), end];
    const labels = {};
    for (const name of ["above", "below"]) {
      let text = c[name] ?? "";
      if (text.length > 85) {
        notes.push(`${notes.length + 1}. ${text}`);
        text = `[${notes.length}]`;
        diagnostics.push({
          code: "long_label",
          message: `${c.id}: long ${name} label moved intact to scheme notes.`,
        });
      }
      labels[name] = wrapText(text, 110, 12);
    }
    return { ...c, points, arc, ...labels, labelPositions: {} };
  });
  // Keep authored routes and neighbouring ring arcs fixed. Automatic paths are
  // revisited against the whole diagram, so a later edge can displace an earlier
  // greedy choice. Each accepted change strictly reduces the shared route cost.
  const locked = (c) => c.arc || c.via?.length;
  const ordered = [...connections].sort(
    (a, b) =>
      Number(!!locked(b)) - Number(!!locked(a)) ||
      distance(a.points[0], a.points.at(-1)) -
        distance(b.points[0], b.points.at(-1)),
  );
  const paths = new Map(connections.map((c) => [c, sampledPath(c.points)]));
  const orderedPorts = (endpointSpec, box, c) => {
    if (endpointSpec.anchor) return [endpoint(endpointSpec, center(box))];
    const id = endpointSpec.item ?? endpointSpec.group;
    const peers = connections.flatMap((other) =>
      ["from", "to"]
        .filter((side) => (other[side].item ?? other[side].group) === id)
        .map((side) => ({
          connection: other,
          target: center(
            boxes.get(
              other[side === "from" ? "to" : "from"].item ??
                other[side === "from" ? "to" : "from"].group,
            ),
          ),
        })),
    );
    const fraction = (axis) => {
      const order = [...peers].sort(
        (a, b) =>
          a.target[axis] - b.target[axis] ||
          connections.indexOf(a.connection) - connections.indexOf(b.connection),
      );
      return (
        (order.findIndex((p) => p.connection === c) + 1) / (order.length + 1)
      );
    };
    const x = box.x + box.w * fraction(0),
      y = box.y + box.drawingHeight * fraction(1);
    return [
      [x, box.y - 12],
      [box.x + box.w + 12, y],
      [x, box.y + box.h + 12],
      [box.x - 12, y],
    ];
  };
  const diagramBounds = extent(roots);
  const route = (c, others, alternative = 0) => {
    const from = boxes.get(c.from.item ?? c.from.group),
      to = boxes.get(c.to.item ?? c.to.group);
    const ac = center(from),
      bc = center(to);
    if (locked(c) || distance(ac, bc) < 1e-6) return false;
    const routingObstacles = [
      ...obstacleBoxes(c),
      ...(!c.from.anchor ? [from] : []),
      ...(!c.to.anchor ? [to] : []),
    ];
    const portCost = (p) =>
      others.reduce(
        (sum, path) =>
          sum +
          Math.max(
            0,
            14 - Math.min(distance(p, path[0]), distance(p, path.at(-1))),
          ) *
            80,
        0,
      );
    const score = (points) => {
      const path = sampledPath(points);
      return (
        routingObstacles.filter((b) => pathHits(path, b)).length * 1000000 +
        others.filter((p) => pathsCross(path, p)).length * 10000 +
        pathLength(path) +
        (points.length > 3 ? 18 * (points.length - 2) : 0) +
        portCost(points[0]) +
        portCost(points.at(-1))
      );
    };
    const starts = orderedPorts(c.from, from, c),
      ends = orderedPorts(c.to, to, c);
    const candidates = [c.points, [endpoint(c.from, bc), endpoint(c.to, ac)]];
    for (const a of starts) for (const b of ends) candidates.push([a, b]);
    // Shared exterior corridors have separate lanes instead of forcing every
    // return path through the same obstacle corner. Anchors remain exact.
    for (const gap of [28, 52, 84])
      for (const side of [0, 1, 2, 3]) {
        const a = starts[c.from.anchor ? 0 : side],
          b = ends[c.to.anchor ? 0 : side];
        const horizontal = side % 2 === 0;
        const lane =
          side === 0
            ? diagramBounds.y - gap
            : side === 2
              ? diagramBounds.y + diagramBounds.h + gap
              : side === 1
                ? diagramBounds.x + diagramBounds.w + gap
                : diagramBounds.x - gap;
        candidates.push(
          horizontal
            ? [a, [a[0], lane], [b[0], lane], b]
            : [a, [lane, a[1]], [lane, b[1]], b],
        );
      }
    const dx = bc[0] - ac[0],
      dy = bc[1] - ac[1],
      len = Math.hypot(dx, dy);
    for (const offset of [75, -75, 120, -120, 200, -200, 320, -320]) {
      const via = [
        (ac[0] + bc[0]) / 2 - (dy / len) * offset,
        (ac[1] + bc[1]) / 2 + (dx / len) * offset,
      ];
      candidates.push([endpoint(c.from, via), via, endpoint(c.to, via)]);
    }
    let best = candidates
      .map((points) => ({ points, score: score(points) }))
      .sort((a, b) => a.score - b.score)[0];
    if (best.score >= 10000) {
      // Multiple ports keep high-degree nodes from forcing unrelated arrows
      // onto the same boundary point. All are outside drawing/caption boxes.
      const ports = (e, b) =>
        e.anchor
          ? [endpoint(e, center(b))]
          : [0.5, 0.25, 0.75].flatMap((t) => [
              [b.x + b.w * t, b.y - 12],
              [b.x + b.w + 12, b.y + b.drawingHeight * t],
              [b.x + b.w * t, b.y + b.h + 12],
              [b.x - 12, b.y + b.drawingHeight * t],
            ]);
      const detour = visibilityRoute(
        [...starts, ...ports(c.from, from)],
        [...ends, ...ports(c.to, to)],
        routingObstacles,
        others,
        portCost,
      );
      if (detour && score(detour) < best.score)
        best = { points: detour, score: score(detour) };
    }
    if (alternative) {
      const choices = [
          best,
          ...candidates.map((points) => ({ points, score: score(points) })),
        ].sort((a, b) => a.score - b.score),
        diverse = [];
      for (const candidate of choices) {
        if (candidate.score >= 1000000) continue;
        const mid = pathAt(sampledPath(candidate.points), 0.5).point;
        if (diverse.every((other) => distance(mid, other.mid) > 40))
          diverse.push({ ...candidate, mid });
        if (diverse.length > alternative) break;
      }
      if (!diverse[alternative]) return false;
      best = diverse[alternative];
    }
    if (alternative || best.score < score(c.points) - 1e-6) {
      c.points = best.points;
      paths.set(c, sampledPath(c.points));
      return true;
    }
    return false;
  };
  const initialPoints = new Map(connections.map((c) => [c, c.points]));
  const refineRoutes = (order) => {
    const routed = [];
    for (const c of order) {
      route(
        c,
        routed.map((other) => paths.get(other)),
      );
      routed.push(c);
    }
    for (let pass = 0; pass < MAX_ROUTING_PASSES; pass++) {
      let changed = false;
      const conflicts = new Map(
        connections.map((c) => [
          c,
          connections.filter(
            (other) =>
              other !== c && pathsCross(paths.get(c), paths.get(other)),
          ).length,
        ]),
      );
      const retry = connections
        .filter((c) => !locked(c) && conflicts.get(c))
        .sort((a, b) => conflicts.get(b) - conflicts.get(a));
      for (const c of retry)
        changed =
          route(
            c,
            connections
              .filter((other) => other !== c)
              .map((other) => paths.get(other)),
          ) || changed;
      if (!changed) break;
    }
  };
  const routeCost = () =>
    connections.reduce(
      (sum, c, i) =>
        sum +
        routeHits(c.points, obstacleBoxes(c)).length * 1000000 +
        connections
          .slice(0, i)
          .filter((other) => pathsCross(paths.get(c), paths.get(other)))
          .length *
          10000 +
        pathLength(paths.get(c)) +
        (c.points.length > 3 ? 18 * (c.points.length - 2) : 0),
      0,
    );
  refineRoutes(ordered);
  if (
    connections.some((c, i) =>
      connections
        .slice(0, i)
        .some((other) => pathsCross(paths.get(c), paths.get(other))),
    )
  ) {
    const saved = new Map(connections.map((c) => [c, c.points])),
      before = routeCost();
    for (const c of connections) {
      c.points = initialPoints.get(c);
      paths.set(c, sampledPath(c.points));
    }
    refineRoutes([
      ...ordered.filter(locked),
      ...ordered.filter((c) => !locked(c)).reverse(),
    ]);
    if (routeCost() >= before)
      for (const c of connections) {
        c.points = saved.get(c);
        paths.set(c, sampledPath(c.points));
      }
  }
  // Rip up a conflicting pair together. One arrow may have to temporarily
  // worsen before its partner can move; accept only a strict global improvement.
  // Keep this bounded and preserve authored routes and ring arcs.
  const conflictPairs = [];
  for (let i = 0; i < connections.length; i++)
    for (let j = 0; j < i; j++) {
      const a = connections[i],
        b = connections[j];
      if (!locked(a) && !locked(b) && pathsCross(paths.get(a), paths.get(b)))
        conflictPairs.push([a, b]);
    }
  for (const pair of conflictPairs.slice(
    0,
    coordinateFlowPairs || kind !== "flow" ? MAX_PAIR_RETRIES : 0,
  ))
    for (const [a, b] of [pair, [...pair].reverse()])
      for (const alternative of [0, 1, 2]) {
        if (!pathsCross(paths.get(a), paths.get(b))) continue;
        const saved = new Map(connections.map((c) => [c, c.points])),
          before = routeCost();
        const rest = connections.filter((c) => c !== a && c !== b);
        route(
          a,
          rest.map((c) => paths.get(c)),
          alternative,
        );
        route(b, [...rest.map((c) => paths.get(c)), paths.get(a)]);
        route(a, [...rest.map((c) => paths.get(c)), paths.get(b)]);
        if (routeCost() >= before)
          for (const c of [a, b]) {
            c.points = saved.get(c);
            paths.set(c, sampledPath(c.points));
          }
      }
  for (const c of connections) c.mid = pathAt(paths.get(c), 0.5).point;
  return connections;
}
