import {recordIDsError} from './id-diagnostics.mjs';
// Authored evidence relationships. Validation establishes references, not chemistry.
import { validateTargets, resolvedTarget } from "./molecules.mjs";
const need = (ok, message) => {
  if (!ok)
    throw Object.assign(new Error(message), {
      code: "invalid_evidence",
      recovery:
        "Inspect the referenced atoms, groups, observations and entities; correct the submitted links. No changes were saved.",
    });
};
const isRecord = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
const index = (rows = [], name) => {
  need(Array.isArray(rows), name + " must be an array");
  const error = recordIDsError(rows.map(r => isRecord(r) ? r.id : undefined), name);
  need(!error, error);
  return new Map(rows.map((r) => [r.id, r]));
};
function selectedAtoms(target, molecules) {
  const t = resolvedTarget(target, molecules);
  need(
    t.atom_ids?.length,
    "Entity assignments require atoms or a named atom group",
  );
  return t.atom_ids;
}
export function validateEvidence(doc, molecules, datasets) {
  need(!Object.hasOwn(doc, "resonances"), "Use entities instead of resonances; convert the saved report before importing it.");
  const entities = index(doc.entities, "entities");
  const alternatives = index(
    doc.assignment_alternatives,
    "assignment_alternatives",
  );
  for (const r of entities.values()) {
    const requireEntity = (ok, message) => need(ok, `Entity ${r.id}: ${message}`);
    requireEntity(
      r.label === undefined || typeof r.label === "string",
      "Entity label must be text",
    );
    requireEntity(r.kind === undefined || (typeof r.kind === "string" && r.kind.trim().length > 0), "Entity kind must be nonempty text");
    requireEntity(!Object.hasOwn(r, "nucleus"), "Store nucleus in entity properties");
    if (r.assignment === undefined) continue;
    requireEntity(isRecord(r.assignment), "Entity assignment must be an object; omit it for an unassigned entity");
    const { mode, targets } = r.assignment;
    requireEntity(
      ["exact", "collective", "ambiguous"].includes(mode),
      "Assignment mode must be exact, collective or ambiguous",
    );
    validateTargets(targets, molecules, `Entity ${r.id}.assignment.targets`);
    requireEntity(targets?.length, "Assignment targets required");
    const whole = targets.filter(t => t.atom_ids === undefined && t.group_id === undefined);
    if (whole.length) {
      requireEntity(mode === "exact" && targets.length === 1, "Whole-molecule assignment requires exact mode and one whole-molecule target");
      continue;
    }
    const count = targets.reduce(
      (n, t) => n + selectedAtoms(t, molecules).length,
      0,
    );
    requireEntity(
      mode !== "exact" || count === 1,
      "Exact assignment must identify one atom; use collective for a group",
    );
    requireEntity(
      mode !== "ambiguous" || count >= 2,
      "Ambiguous assignment requires multiple candidate atoms",
    );
    const keys = targets.flatMap((t) =>
      selectedAtoms(t, molecules).map((id) => t.molecule_id + "/" + id),
    );
    requireEntity(new Set(keys).size === keys.length, "Assignment repeats an atom");
  }
  const grouped = new Set();
  for (const group of alternatives.values()) {
    need(
      Array.isArray(group.alternatives) && group.alternatives.length >= 2,
      "Assignment alternatives require at least two explicit possibilities",
    );
    let expected;
    const signatures = new Set();
    for (const possibility of group.alternatives) {
      need(
        Array.isArray(possibility) && possibility.length > 0,
        "Each assignment possibility requires entity/target pairs",
      );
      need(possibility.every(isRecord), "Assignment alternatives require entity/target objects");
      const ids = possibility.map((pair) => pair.entity_id);
      need(
        ids.every((id) => entities.has(id)) &&
          new Set(ids).size === ids.length,
        "Alternative references unknown or repeated entity",
      );
      const key = [...ids].sort().join("/");
      need(
        expected === undefined || expected === key,
        "Each possibility must address the same entities",
      );
      expected = key;
      const atoms = [];
      const mappings = [];
      for (const pair of possibility) {
        validateTargets([pair.target], molecules, `Assignment alternative ${group.id}, entity ${pair.entity_id}.target`);
        const members = selectedAtoms(pair.target, molecules);
        const keys = members.map(id => pair.target.molecule_id + "/" + id).sort();
        atoms.push(...keys);
        mappings.push([pair.entity_id, keys]);
      }
      need(
        new Set(atoms).size === atoms.length,
        "A one-to-one possibility cannot assign overlapping atom sets to different entities",
      );
      const signature = JSON.stringify(mappings.sort((a, b) => a[0].localeCompare(b[0])));
      need(!signatures.has(signature), "Repeated assignment possibility");
      signatures.add(signature);
    }
    for (const { entity_id: id } of group.alternatives[0]) {
      need(
        !grouped.has(id) && !entities.get(id).assignment,
        "An entity cannot have both a direct assignment and a paired alternative",
      );
      grouped.add(id);
    }
  }
  for (const a of doc.annotations ?? []) {
    need(!Object.hasOwn(a, "resonances"), "Use observation entities instead of resonances");
    if (a.entities === undefined) continue;
    need(
      Array.isArray(a.entities),
      "Observation entities must be an array",
    );
    const links = new Set();
    for (const link of a.entities) {
      need(isRecord(link), "Entity link must be an object");
      const key = JSON.stringify([link.entity_id, link.axis]);
      need(!links.has(key), "Observation " + a.id + " repeats an entity/axis link");
      links.add(key);
      need(
        entities.has(link.entity_id),
        "Observation " +
          a.id +
          " references unknown entity " +
          link.entity_id,
      );
      need(
        link.axis === undefined ||
          (a.anchor.asset_id ? ['x', 'y'].includes(link.axis) : Object.hasOwn(datasets.get(a.anchor.dataset_id).axes ?? {}, link.axis)),
        `Observation ${a.id}: unknown entity axis ${JSON.stringify(link.axis)} for entity ${JSON.stringify(link.entity_id)}`,
      );
    }
  }
}
export function projectedAnnotations(pkg) {
  const entities = new Map((pkg.doc.entities ?? []).map((r) => [r.id, r]));
  const alternatives = new Map();
  for (const g of pkg.doc.assignment_alternatives ?? [])
    for (const [alternative_index, option] of g.alternatives.entries())
      for (const pair of option) {
        if (!alternatives.has(pair.entity_id))
          alternatives.set(pair.entity_id, []);
        alternatives
          .get(pair.entity_id)
          .push({
            ...resolvedTarget(pair.target, pkg.molecules),
            mode: selectedAtoms(pair.target, pkg.molecules).length === 1 ? "exact" : "collective",
            alternative_id: g.id,
            alternative_index,
          });
      }
  return (pkg.doc.annotations ?? []).map((a) => {
    const targets = (a.targets ?? []).map((t) =>
      resolvedTarget(t, pkg.molecules),
    );
    const evidence = [];
    for (const link of a.entities ?? []) {
      const r = entities.get(link.entity_id);
      const assigned =
        r.assignment?.targets.map((t) => ({ ...t, mode: r.assignment.mode })) ??
        alternatives.get(r.id) ??
        [];
      for (const t of assigned)
        targets.push({
          ...resolvedTarget(t, pkg.molecules),
          entity_id: r.id,
        });
      evidence.push({
        entity_id: r.id,
        label: r.label ?? r.id,
        kind: r.kind,
        axis: link.axis,
        mode:
          r.assignment?.mode ??
          (alternatives.has(r.id) ? "paired ambiguity" : "unassigned"),
      });
    }
    const unique = [
      ...new Map(targets.map((t) => [JSON.stringify(t), t])).values(),
    ];
    return {
      ...a,
      ...(unique.length ? { targets: unique } : {}),
      ...(evidence.length ? { evidence } : {}),
    };
  });
}
