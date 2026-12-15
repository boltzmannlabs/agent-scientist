import {depiction as depictionSchema, moleculeContent} from './report-schema-bundle.mjs';
import {isDeepStrictEqual} from 'node:util';
import {validateScheme} from '../web/scheme-contract.mjs';
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { scienceEnvironment, runtimeHome } from "./science-runtime.mjs";

import { readyRuntime } from "./ready-runtime.mjs";

const cache = new Map();
const script = fileURLToPath(new URL("./draw_molecules.py", import.meta.url));
const check = (ok, message, details = {}) => {
  if (!ok) throw Object.assign(new Error(message), details);
};
export const isMolecularView = (v) => ["molecules", "scheme"].includes(v?.kind);

async function depict(records) {
  const home = runtimeHome(),
    runtime = await readyRuntime();
  const env = await scienceEnvironment(home);
  return new Promise((resolve, reject) => {
    const child = spawn(runtime.python, ["-I", script], {
      env,
      windowsHide: true,
      stdio: ["pipe", "pipe", "pipe"],
    });
    let stdout = "",
      stderr = "";
    const timer = setTimeout(() => child.kill(), 60000);
    child.stdin.on("error", () => {}); // Process failure is reported on close/error.
    child.stdout.on("data", (chunk) => {
      stdout += chunk;
    });
    child.stderr.on("data", (chunk) => {
      stderr = (stderr + chunk).slice(-4000);
    });
    child.once("error", (e) => {
      clearTimeout(timer);
      reject(e);
    });
    child.once("close", (code) => {
      clearTimeout(timer);
      if (code !== 0)
        return reject(
          new Error(
            `Molecule depiction failed: ${stderr || "worker stopped or timed out"}`,
          ),
        );
      try {
        resolve(JSON.parse(stdout));
      } catch {
        reject(new Error("Invalid molecule renderer response"));
      }
    });
    child.stdin.end(JSON.stringify(records));
  });
}

export async function loadMolecules(records = {}) {
  check(
    records && typeof records === "object" && !Array.isArray(records),
    "molecules must be an object keyed by molecule ID",
  );
  const entries = Object.entries(records);
  for (const [id, r] of entries) {
    check(/^(?!\.{1,2}$)[\w.-]+$/.test(id), "Invalid molecule ID");
    check(
      r && typeof r.smiles === "string" && r.smiles.trim(),
      `${id}: nonempty smiles required`,
      {
        code: "invalid_smiles",
        molecule_id: id,
        recovery: "Supply a nonempty SMILES/CXSMILES for this molecule.",
      },
    );
    moleculeContent.parse(r);
    check(
      r.title === undefined || (typeof r.title === "string" && r.title.trim()),
      `${id}: title must be nonempty text`,
    );
    if (r.depiction !== undefined) {
      const validated = depictionSchema.safeParse(r.depiction);
      check(validated.success, id + ": invalid depiction: " + validated.error?.message, {
        code: "invalid_depiction",
        molecule_id: id,
      });
    }
  }
  const keys = entries.map(([, r]) =>
    JSON.stringify([
      r.smiles,
      r.graph,
      r.geometry,
      r.depiction,
      r.hydrogen_reference,
      r.groups,
    ]),
  );
  const missing = [...new Set(keys)].filter((key) => !cache.has(key));
  const results = missing.length
    ? await depict(missing.map((key) => entries[keys.indexOf(key)][1]))
    : [];
  const batch = new Map(
    keys.filter((key) => cache.has(key)).map((key) => [key, cache.get(key)]),
  );
  missing.forEach((key, i) => {
    batch.set(key, results[i]);
    if (!results[i]?.error) cache.set(key, results[i]);
  });
  while (cache.size > 128) cache.delete(cache.keys().next().value);
  return new Map(
    entries.map(([id, r], i) => {
      const drawing = batch.get(keys[i]);
      check(drawing && !drawing.error, id + ": " + drawing?.error, {
        code: drawing?.code ?? (r.depiction !== undefined ? "invalid_depiction" : r.geometry ? "invalid_geometry" : "invalid_smiles"),
        molecule_id: id,
        recovery: r.depiction !== undefined
          ? "Use inspect_molecule atom IDs and complete visible-atom coordinates; preserve stored stereochemistry. No changes were saved."
          : r.geometry
          ? "Use the inspected molecule and preserve its atom IDs and stereochemical correspondence. No changes were saved."
          : "Correct the SMILES/CXSMILES or molecular group references; no records in this update were saved.",
      });
      return [id, { ...r, id, title: r.title ?? id, ...drawing }];
    }),
  );
}

// Derived occurrence drawings stay outside the authored document and its revision.
export async function resolveMolecularDepictions(views, molecules) {
  const overrides = [];
  for (const view of views) {
    for (const item of view.kind === 'scheme' ? view.items ?? [] : []) {
      check(!Object.hasOwn(item, '_drawing'), 'Scheme drawings are generated; supply depiction instead');
      if (item.depiction === undefined) continue;
      check(item.kind === 'molecule' && item.representation !== '3d', 'Occurrence depiction requires a 2D molecule item');
      overrides.push({view, item});
    }
  }
  if (!overrides.length) return views;
  let drawings;
  try {
    drawings = await loadMolecules(Object.fromEntries(overrides.map(({item}, index) => [
      'drawing-' + index, {...storedMolecule(molecules.get(item.molecule_id)), depiction: item.depiction},
    ])));
  } catch (error) {
    const index = /^drawing-(\d+)$/.exec(error.molecule_id ?? '')?.[1];
    if (index !== undefined) {
      const {view, item} = overrides[Number(index)];
      error.message = view.id + '/' + item.id + ': ' + error.message.replace(/^drawing-\d+: /, '');
      Object.assign(error, {molecule_id:item.molecule_id, view_id:view.id, item_id:item.id});
    }
    throw error;
  }
  const byItem = new Map(overrides.map(({item}, index) => [item, {...drawings.get('drawing-' + index), id: item.molecule_id}]));
  return views.map(view => view.kind !== 'scheme' || !view.items ? view : {
    ...view, items: view.items.map(item => byItem.has(item) ? {...item, _drawing: byItem.get(item)} : item),
  });
}

export function moleculeIDs(ids, molecules, context, allowEmpty = false) {
  check(
    Array.isArray(ids) &&
      (allowEmpty || ids.length > 0) &&
      ids.every((id) => typeof id === "string"),
    `${context}: molecule_ids must reference existing molecules`,
  );
  for (const id of ids)
    check(
      molecules.has(id),
      `${context}: molecule_ids reference unknown molecule ${id}`,
      {
        code: "unknown_molecule",
        molecule_id: id,
        recovery:
          "Add this molecule in the same update, or use an existing molecule ID from inspect_report.",
      },
    );
}

export function validateMolecularView(v, molecules, assets = []) {
  if (v.kind === "molecules") {
    moleculeIDs(v.molecule_ids, molecules, v.id);
    check(
      v.representation === undefined || ["2d", "3d"].includes(v.representation),
      "representation must be 2d or 3d",
    );
    if (v.representation === "3d")
      for (const id of v.molecule_ids)
        check(
          molecules.get(id).geometry,
          id + ": 3D view requires coordinates",
        );
  } else {
    validateScheme(v, molecules, assets);
  }
}

export function validateTargets(targets, molecules, context = "Target") {
  if (targets === undefined) return;
  const need = (ok, message, details) => check(ok, context + ": " + message, details);
  need(
    Array.isArray(targets) && targets.length > 0,
    "Annotation targets must be a nonempty array",
  );
  for (const t of targets) {
    const m = molecules.get(t?.molecule_id);
    need(
      m,
      `Annotation target references an unknown molecule: ${t?.molecule_id}`,
      {
        code: "unknown_molecule",
        molecule_id: t?.molecule_id,
        recovery:
          "Use an existing molecule ID from inspect_report, or add the molecule before linking it.",
      },
    );
    need(!(t.atom_ids && t.group_id), "Use atom_ids OR group_id");
    need(
      !t.group_id || Object.hasOwn(m.groups ?? {}, t.group_id),
      t.molecule_id + ": unknown group " + t.group_id,
    );
    need(
      t.atom_ids === undefined ||
        (Array.isArray(t.atom_ids) &&
          t.atom_ids.length > 0 &&
          new Set(t.atom_ids).size === t.atom_ids.length),
      `${t.molecule_id}: target atom_ids must reference distinct existing atoms`,
    );
    for (const atom_id of t.atom_ids ?? [])
      need(
        m.atoms.some((a) => a.id === atom_id),
        `${t.molecule_id}: target atom_ids reference unknown atom ${atom_id}`,
        {
          code: "unknown_atom",
          molecule_id: t.molecule_id,
          atom_id,
          recovery:
            "Call inspect_molecule and use its atom IDs; do not use atom-map numbers or canonical SMILES indices.",
        },
      );
  }
}

export function checkMoleculeIdentity(previous, next) {
  // A changed SMILES may renumber atoms even when canonical connectivity is equal.
  for (const [id, m] of previous.molecules) {
    const updated = next.molecules.get(id);
    check(
      !updated || updated.fingerprint === m.fingerprint,
      `Molecule ${id} changed: use a new molecule ID so atom references cannot silently move`,
      {
        code: "molecule_identity_changed",
        molecule_id: id,
        recovery:
          "Keep the exact original SMILES for metadata-only updates. For a revised structure, add a new molecule ID and update references explicitly.",
      },
    );
    check(
      !updated ||
        !m.hydrogen_reference ||
        isDeepStrictEqual(updated.hydrogen_reference, m.hydrogen_reference),
      id + ": retain the established hydrogen correspondence",
      { code: "invalid_geometry", molecule_id: id },
    );
  }
}

export function storedMolecule(molecule) {
  const {
    svg,
    width,
    height,
    atoms,
    bonds,
    canonical_smiles,
    formula,
    fingerprint,
    stereo_notes,
    id,
    ...record
  } = molecule;
  return record;
}
export function resolvedTarget(t, molecules) {
  const m = molecules.get(t.molecule_id);
  return {
    ...t,
    ...(t.group_id ? { atom_ids: [...m.groups[t.group_id].atom_ids] } : {}),
  };
}
