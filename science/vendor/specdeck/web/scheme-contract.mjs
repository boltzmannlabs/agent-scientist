// Authored scheme validation and legacy normalization; no layout or rendering.
export const ARROWS = [
  "forward",
  "equilibrium",
  "reversible",
  "resonance",
  "retrosynthetic",
  "blocked",
];
const check = (ok, message) => {
  if (!ok) throw new Error(message);
};
const idOK = (id) => typeof id === "string" && /^(?!\.{1,2}$)[\w.-]+$/.test(id);
const point = (p) =>
  Array.isArray(p) && p.length === 2 && p.every(Number.isFinite);
export function normalizeScheme(view) {
  if (view.items)
    return {
      ...view,
      groups: view.groups ?? [],
      connections: view.connections ?? [],
    };
  const items = [],
    groups = [],
    connections = [];
  for (const [i, s] of (view.steps ?? []).entries()) {
    for (const side of ["from", "to"]) {
      const ids = s[side].map((m, j) => {
        const id = `s${i}-${side}-${j}`;
        items.push({ id, kind: "molecule", molecule_id: m });
        return id;
      });
      groups.push({ id: `s${i}-${side}`, item_ids: ids, separator: "plus" });
    }
    connections.push({
      id: `step-${i}`,
      from: { group: `s${i}-from` },
      to: { group: `s${i}-to` },
      arrow: s.arrow ?? "forward",
      above: s.label,
    });
  }
  return {
    ...view,
    items,
    groups,
    connections,
    layout: { kind: "rows" },
  };
}
export function schemeMoleculeIDs(view) {
  return normalizeScheme(view)
    .items.map((i) => i.molecule_id)
    .filter(Boolean);
}
export function validateScheme(view, molecules, assets = []) {
  const hasItems = Array.isArray(view.items);
  check(
    hasItems !== Array.isArray(view.steps),
    `${view.id}: supply items OR legacy steps`,
  );
  if (!hasItems) {
    check(
      view.groups === undefined &&
        view.connections === undefined &&
        view.layout === undefined,
      "Legacy steps cannot be combined with graph layout fields",
    );
    check(view.steps.length > 0, "Scheme steps required");
    for (const s of view.steps) {
      check(
        s &&
          ["from", "to"].every(
            (k) =>
              Array.isArray(s[k]) &&
              s[k].length &&
              s[k].every((id) => molecules.has(id)),
          ),
        "Scheme step references unknown molecule",
      );
      check(
        s.label === undefined || typeof s.label === "string",
        "Step label must be text",
      );
      check(
        s.arrow === undefined || ARROWS.includes(s.arrow),
        "Unsupported arrow",
      );
    }
  }
  const v = normalizeScheme(view),
    ids = new Set(),
    itemIds = new Set(),
    grouped = new Set(),
    groupIds = new Set();
  check(
    v.items.length > 0 && v.items.length <= 200,
    "Scheme requires 1–200 items",
  );
  const register = (id) => {
    check(idOK(id) && !ids.has(id), "Scheme IDs must be valid and unique");
    ids.add(id);
  };
  const text = (s, name) =>
    check(
      s === undefined || (typeof s === "string" && s.length <= 20000),
      `${name} must be text (at most 20000 characters)`,
    );
  const size = (s) =>
    check(
      s === undefined || (point(s) && s.every((n) => n >= 24 && n <= 2000)),
      "Size must be [width,height], each 24–2000",
    );
  for (const i of v.items) {
    register(i.id);
    itemIds.add(i.id);
    check(
      ["molecule", "text", "image"].includes(i.kind),
      "Unknown scheme item kind",
    );
    if (i.molecule_id !== undefined)
      check(
        molecules.has(i.molecule_id),
        "Unknown scheme molecule " + i.molecule_id,
      );
    check(i.depiction === undefined || (i.kind === "molecule" && i.representation !== "3d"), "Occurrence depiction requires a 2D molecule item");
    if (i.kind === "molecule") {
      check(molecules.has(i.molecule_id), "Molecule item needs molecule_id");
      check(
        i.representation === undefined ||
          ["2d", "3d"].includes(i.representation),
        "Unsupported representation",
      );
      if (i.representation === "3d")
        check(
          molecules.get(i.molecule_id).geometry,
          "3D item requires stored geometry",
        );
      if (i.orientation !== undefined)
        check(
          i.representation === "3d" &&
            Array.isArray(i.orientation) &&
            i.orientation.length === 3 &&
            i.orientation.every(Number.isFinite) &&
            i.orientation[2] >= 0.3 &&
            i.orientation[2] <= 4,
          "orientation requires 3d and [yaw,pitch,zoom], zoom 0.3–4",
        );
    } else if (i.kind === "text")
      check(
        typeof i.text === "string" && i.text.trim() && i.text.length <= 2000,
        "Text item requires text",
      );
    else {
      check(
        assets.some((a) => a.id === i.asset_id),
        "Unknown image asset " + i.asset_id,
      );
      check(
        typeof i.alt === "string" && i.alt.trim(),
        "Image item requires alt text",
      );
    }
    text(i.caption, "Caption");
    size(i.size);
    check(
      i.position === undefined || point(i.position),
      "Item position must be [x,y]",
    );
  }
  check(
    v.groups.length <= 200 && v.connections.length <= 400,
    "Too many groups or connections",
  );
  for (const g of v.groups) {
    register(g.id);
    groupIds.add(g.id);
    check(
      Array.isArray(g.item_ids) &&
        g.item_ids.length &&
        g.item_ids.every((id) => itemIds.has(id) && !grouped.has(id)) &&
        new Set(g.item_ids).size === g.item_ids.length,
      "Groups must contain existing items, each in only one group",
    );
    g.item_ids.forEach((id) => grouped.add(id));
    check(
      g.separator === undefined || ["plus", "none"].includes(g.separator),
      "Unsupported group separator",
    );
    check(
      g.position === undefined || point(g.position),
      "Group position must be [x,y]",
    );
    check(
      g.item_ids.every((id) => !v.items.find((i) => i.id === id).position),
      "Position the group, not its members",
    );
  }
  const endpoint = (e) => {
    check(
      e &&
        (e.item !== undefined) !== (e.group !== undefined) &&
        Object.keys(e).every((k) => ["item", "group", "anchor"].includes(k)),
      "Endpoint requires item OR group and optional anchor; atom/bond endpoints are unsupported",
    );
    check(
      e.item !== undefined ? itemIds.has(e.item) : groupIds.has(e.group),
      "Unknown connection endpoint",
    );
    check(
      e.anchor === undefined ||
        (point(e.anchor) && e.anchor.every((n) => n >= 0 && n <= 1)),
      "Anchor must be normalized [x,y]",
    );
  };
  for (const c of v.connections) {
    register(c.id);
    endpoint(c.from);
    endpoint(c.to);
    check(
      c.arrow === undefined || ARROWS.includes(c.arrow),
      "Unsupported arrow",
    );
    text(c.above, "Arrow label");
    text(c.below, "Arrow label");
    check(
      c.via === undefined ||
        (Array.isArray(c.via) && c.via.length <= 8 && c.via.every(point)),
      "via must contain at most 8 routing points",
    );
  }
  const layout = v.layout ?? { kind: "flow" };
  check(
    ["flow", "cycle", "manual"].includes(layout.kind) ||
      (!hasItems && layout.kind === "rows"),
    "Unsupported scheme layout",
  );
  check(
    layout.direction === undefined ||
      ["right", "down"].includes(layout.direction),
    "Flow direction must be right or down",
  );
  const roots = [...groupIds, ...[...itemIds].filter((id) => !grouped.has(id))];
  if (layout.kind === "cycle")
    check(
      Array.isArray(layout.order) &&
        layout.order.length >= 3 &&
        new Set(layout.order).size === layout.order.length &&
        layout.order.every((id) => roots.includes(id)),
      "Cycle order requires at least three distinct top-level items/groups",
    );
  if (layout.kind === "manual")
    check(
      [...v.groups, ...v.items.filter((i) => !grouped.has(i.id))].every((i) =>
        point(i.position),
      ),
      "Manual layout requires every top-level position",
    );
  text(v.explanation, "Scheme explanation");
  return v;
}
