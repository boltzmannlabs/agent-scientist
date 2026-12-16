// Shared, deterministic path geometry for routing and diagnostics. No DOM or I/O.
export const distance = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);
export function samplePath(points) {
  if (points.length !== 3) return points;
  const steps = Math.min(
    256,
    Math.max(
      32,
      Math.ceil(
        (distance(points[0], points[1]) + distance(points[1], points[2])) / 8,
      ),
    ),
  );
  return Array.from({ length: steps + 1 }, (_, i) => {
    const t = i / steps;
    return [0, 1].map(
      (k) =>
        (1 - t) ** 2 * points[0][k] +
        2 * (1 - t) * t * points[1][k] +
        t * t * points[2][k],
    );
  });
}
export function segmentHits(a, b, box, pad = 10) {
  const lo = [box.x - pad, box.y - pad],
    hi = [box.x + box.w + pad, box.y + box.h + pad];
  let t0 = 0,
    t1 = 1;
  for (let k = 0; k < 2; k++) {
    const d = b[k] - a[k];
    if (Math.abs(d) < 1e-9) {
      if (a[k] < lo[k] || a[k] > hi[k]) return false;
    } else {
      const ts = [(lo[k] - a[k]) / d, (hi[k] - a[k]) / d].sort((a, b) => a - b);
      t0 = Math.max(t0, ts[0]);
      t1 = Math.min(t1, ts[1]);
      if (t0 > t1) return false;
    }
  }
  return true;
}
export const pathHits = (path, box, pad = 10) =>
  path.slice(1).some((p, i) => segmentHits(path[i], p, box, pad));
export const routeHits = (points, boxes) =>
  boxes.filter((b) => pathHits(samplePath(points), b));
export const pathLength = (path) =>
  path.slice(1).reduce((n, p, i) => n + distance(path[i], p), 0);
const sub = (a, b) => a.map((v, i) => v - b[i]);
// Endpoint contact is allowed. Intersections and collinear overlap away from a
// shared terminal are not. This also catches coincident authored return arrows.
export function pathsCross(a, b) {
  if (a.length * b.length > 16) {
    const bounds = (path) => {
      let x = Infinity,
        y = Infinity,
        right = -Infinity,
        bottom = -Infinity;
      for (const p of path) {
        x = Math.min(x, p[0]);
        y = Math.min(y, p[1]);
        right = Math.max(right, p[0]);
        bottom = Math.max(bottom, p[1]);
      }
      return { x, y, right, bottom };
    };
    const aa = bounds(a),
      bb = bounds(b);
    if (
      aa.right + 1e-8 < bb.x ||
      bb.right + 1e-8 < aa.x ||
      aa.bottom + 1e-8 < bb.y ||
      bb.bottom + 1e-8 < aa.y
    )
      return false;
  }
  let overlap = 0;
  // Most segment pairs are far apart. Reject their bounds before any vector
  // arithmetic; sampled curves otherwise dominate dense-layout refinement.
  for (let i = 1; i < a.length; i++)
    for (let j = 1; j < b.length; j++) {
      const p = a[i - 1],
        p1 = a[i],
        q = b[j - 1],
        q1 = b[j];
      if (
        Math.max(p[0], p1[0]) + 1e-8 < Math.min(q[0], q1[0]) ||
        Math.max(q[0], q1[0]) + 1e-8 < Math.min(p[0], p1[0]) ||
        Math.max(p[1], p1[1]) + 1e-8 < Math.min(q[1], q1[1]) ||
        Math.max(q[1], q1[1]) + 1e-8 < Math.min(p[1], p1[1])
      )
        continue;
      const rx = p1[0] - p[0],
        ry = p1[1] - p[1],
        sx = q1[0] - q[0],
        sy = q1[1] - q[1],
        qx = q[0] - p[0],
        qy = q[1] - p[1];
      const den = rx * sy - ry * sx;
      if (Math.abs(den) < 1e-8) {
        if (Math.abs(qx * ry - qy * rx) > 1e-6 || Math.hypot(rx, ry) < 1e-6)
          continue;
        const k = Math.abs(rx) > Math.abs(ry) ? 0 : 1;
        const lo = Math.max(Math.min(p[k], p1[k]), Math.min(q[k], q1[k]));
        const hi = Math.min(Math.max(p[k], p1[k]), Math.max(q[k], q1[k]));
        overlap += Math.max(0, hi - lo);
        if (overlap > 2) return true;
      } else {
        const t = (qx * sy - qy * sx) / den,
          u = (qx * ry - qy * rx) / den;
        if (t < 0 || t > 1 || u < 0 || u > 1) continue;
        const x = p[0] + t * rx,
          y = p[1] + t * ry;
        const terminal = (path) =>
          Math.hypot(x - path[0][0], y - path[0][1]) < 2 ||
          Math.hypot(x - path.at(-1)[0], y - path.at(-1)[1]) < 2;
        if (!(terminal(a) && terminal(b))) return true;
      }
    }
  return false;
}
export function pathAt(path, fraction) {
  const total = pathLength(path);
  let remaining = total * fraction;
  for (let i = 1; i < path.length; i++) {
    const length = distance(path[i - 1], path[i]);
    if (length > 1e-8 && (remaining <= length || i === path.length - 1))
      return {
        point: path[i - 1].map(
          (v, k) => v + (path[i][k] - v) * Math.min(1, remaining / length),
        ),
        tangent: sub(path[i], path[i - 1]),
      };
    remaining -= length;
  }
  return { point: path[0], tangent: [1, 0] };
}
// Fallback visibility graph. Corners are outside the full drawing/caption boxes;
// every edge is checked against all obstacles. Bound the candidate count, not
// the checks, so large graphs may report an unresolved route but never hide one.
export function visibilityRoute(
  starts,
  ends,
  obstacles,
  otherPaths = [],
  portCost = () => 0,
) {
  const middle = starts[0].map((v, k) => (v + ends[0][k]) / 2);
  const nearby = [...obstacles]
    .sort(
      (a, b) =>
        distance([a.x + a.w / 2, a.y + a.h / 2], middle) -
        distance([b.x + b.w / 2, b.y + b.h / 2], middle),
    )
    .slice(0, 24);
  const points = [
    ...starts,
    ...ends,
    ...nearby.flatMap((b) => [
      [b.x - 22, b.y - 22],
      [b.x + b.w + 22, b.y - 22],
      [b.x + b.w + 22, b.y + b.h + 22],
      [b.x - 22, b.y + b.h + 22],
    ]),
  ];
  const count = points.length,
    costs = Array(count).fill(Infinity),
    prev = Array(count).fill(-1),
    done = new Set();
  starts.forEach((p, i) => (costs[i] = portCost(p)));
  let end = -1;
  while (done.size < count) {
    let at = -1;
    for (let i = 0; i < count; i++)
      if (!done.has(i) && (at < 0 || costs[i] < costs[at])) at = i;
    if (at < 0 || !Number.isFinite(costs[at])) break;
    if (at >= starts.length && at < starts.length + ends.length) {
      end = at;
      break;
    }
    done.add(at);
    for (let to = starts.length; to < count; to++) {
      if (
        done.has(to) ||
        to === at ||
        obstacles.some((b) => segmentHits(points[at], points[to], b, 10))
      )
        continue;
      const crossing = otherPaths.filter((p) =>
        pathsCross([points[at], points[to]], p),
      ).length;
      const cost =
        costs[at] +
        distance(points[at], points[to]) +
        18 +
        crossing * 10000 +
        (to < starts.length + ends.length ? portCost(points[to]) : 0);
      if (cost < costs[to]) {
        costs[to] = cost;
        prev[to] = at;
      }
    }
  }
  if (end < 0) return null;
  const path = [];
  for (let at = end; at >= 0; at = prev[at]) path.unshift(points[at]);
  // Three points mean a quadratic in the existing renderer. Keep polygon routes
  // unambiguous without adding a public route type or changing authored fields.
  if (path.length === 3)
    path.splice(
      1,
      0,
      path[0].map((v, k) => (v + path[1][k]) / 2),
    );
  return path;
}

export const overlaps = (a, b, pad = 0) =>
  a.x < b.x + b.w + pad &&
  a.x + a.w + pad > b.x &&
  a.y < b.y + b.h + pad &&
  a.y + a.h + pad > b.y;
export const extent = (bs) => {
  const x = Math.min(...bs.map((b) => b.x)),
    y = Math.min(...bs.map((b) => b.y));
  return {
    x,
    y,
    w: Math.max(...bs.map((b) => b.x + b.w)) - x,
    h: Math.max(...bs.map((b) => b.y + b.h)) - y,
  };
};
export const fitScore = (bs, viewport) => {
  const b = extent(bs);
  return Math.min(viewport.width / (b.w + 50), viewport.height / (b.h + 90));
};
export function arcPoint(arc, t, radius = arc.radius) {
  const a = arc.startAngle + (arc.endAngle - arc.startAngle) * t;
  return [
    arc.center[0] + radius * Math.cos(a),
    arc.center[1] + radius * Math.sin(a),
  ];
}
