import {duplicateIDs, idList} from './id-diagnostics.mjs';
import {assetMetadata} from './assets.mjs';
import {reportDates} from './report-dates.mjs';
import {depictionWarnings} from './depiction-warnings.mjs';
import {detailsSearchValues} from './details-value.mjs';
import {applyRecordUpdates} from './record-updates.mjs';
import {schemeMoleculeIDs} from '../web/scheme-contract.mjs';
import {viewDisplaysAnchor} from '../web/view-group-model.mjs';
import { requireValue, summary, materializedDocument } from "./package.mjs";
import { projectedAnnotations } from "./evidence.mjs";

function checkRemovals(ids, records, field) {
  const duplicates = duplicateIDs(ids);
  requireValue(!duplicates.length, field + ': duplicate removal ID' + (duplicates.length === 1 ? ' ' : 's: ') + idList(duplicates));
  const unknown = ids.filter(id => typeof id !== 'string' || !records.has(id));
  requireValue(!unknown.length, field + ': unknown removal ID' + (unknown.length === 1 ? ' ' : 's: ') + idList(unknown));
}

// Collection upserts replace authored records; update_records preserves omitted fields.
// Omitted collections remain unchanged.
export function applyEdits(pkg, edit) {
  const doc = materializedDocument(pkg);
  const allowed = [
    "title",
    "updates",
    "assets",
    "sources",
    "datasets",
    "molecules",
    "views",
    "view_order",
    "annotations",
    "entities",
    "assignment_alternatives",
    "remove",
  ];
  requireValue(
    edit && typeof edit === "object" && !Array.isArray(edit),
    "Edit must be an object",
  );
  requireValue(
    Object.keys(edit).every((k) => allowed.includes(k)),
    "Unknown edit field",
  );
  if (edit.updates !== undefined) {
    requireValue(Object.keys(edit).length === 1, 'Do not combine updates with replacement or removal operations');
    return applyRecordUpdates(doc, edit);
  }
  const remove = edit.remove ?? {};
  requireValue(
    Object.keys(remove).every((k) =>
      [
        "assets",
        "sources",
        "datasets",
        "molecules",
        "views",
        "annotations",
        "entities",
        "assignment_alternatives",
      ].includes(k),
    ),
    "Unknown removal collection",
  );
  if (edit.title !== undefined) doc.title = edit.title;
  for (const field of [
    "assets",
    "sources",
    "datasets",
    "views",
    "annotations",
    "entities",
    "assignment_alternatives",
  ]) {
    if (edit[field] === undefined && remove[field] === undefined) continue;
    const additions = edit[field] ?? [];
    const removals = remove[field] ?? [];
    requireValue(
      Array.isArray(additions) && Array.isArray(removals),
      field + " edits must be arrays",
    );
    const duplicates = duplicateIDs(additions.map(v => v?.id));
    requireValue(!duplicates.length, field + ': duplicate update IDs: ' + idList(duplicates));
    const records = new Map((doc[field] ?? []).map((v) => [v.id, v]));
    checkRemovals(removals, records, field);
    for (const id of removals) records.delete(id);
    for (const value of additions) {
      requireValue(
        value && typeof value.id === "string",
        field + ": record ID required",
      );
      requireValue(
        !removals.includes(value.id),
        "Cannot update and remove the same ID",
      );
      records.set(value.id, value);
    }
    doc[field] = [...records.values()];
  }
  doc.molecules = { ...(doc.molecules ?? {}) };
  requireValue(
    Array.isArray(remove.molecules ?? []),
    "Molecule removals must be an array",
  );
  checkRemovals(remove.molecules ?? [], new Set(Object.keys(doc.molecules)), 'molecules');
  for (const id of remove.molecules ?? []) delete doc.molecules[id];
  if (edit.molecules !== undefined) {
    requireValue(
      edit.molecules &&
        typeof edit.molecules === "object" &&
        !Array.isArray(edit.molecules),
      "molecules must be keyed by ID",
    );
    for (const [id, molecule] of Object.entries(edit.molecules)) {
      requireValue(
        !(remove.molecules ?? []).includes(id),
        "Cannot update and remove the same molecule",
      );
      const old = Object.hasOwn(doc.molecules, id) ? doc.molecules[id] : undefined;
      requireValue(
        typeof molecule.smiles === "string" && molecule.smiles.length > 0,
        "Molecule replacements require SMILES/CXSMILES; use update_records for field edits",
      );
      const value = { ...molecule };
      if (
        old &&
        molecule.smiles === old.smiles
      ) {
        value.graph = old.graph;
        if (old.hydrogen_reference)
          value.hydrogen_reference = old.hydrogen_reference;
      }
      Object.defineProperty(doc.molecules, id, {
        value,
        enumerable: true,
        configurable: true,
        writable: true,
      });
    }
  }
  if (edit.view_order !== undefined) {
    const records = new Map(doc.views.map(v => [v.id, v]));
    const order = edit.view_order;
    requireValue(Array.isArray(order), 'view_order must be an array');
    const supplied = new Set(order);
    const reasons = [
      ['missing', [...records.keys()].filter(id => !supplied.has(id))],
      ['unknown', order.filter(id => !records.has(id))],
      ['duplicate', duplicateIDs(order)],
    ].filter(([, ids]) => ids.length).map(([reason, ids]) => reason + ' ' + idList(ids));
    requireValue(!reasons.length, 'view_order: ' + reasons.join('; '));
    doc.views = order.map(id => records.get(id));
  }
  return doc;
}

function inspectedView(view) {
  return view.kind === 'scheme' && view.items
    ? {...view, items:view.items.map(({_drawing, ...item}) => item)} : view;
}

// Model-facing metadata excludes drawing payloads and numerical samples.
export function inspectReport(pkg) {
  return compactSummary(summary(pkg));
}
export function compactSummary(session) {
  return {
    ...session,
    ...(session.views ? {views:session.views.map(inspectedView)} : {}),
    molecules: Object.fromEntries(
      Object.entries(session.molecules ?? {}).map(([id, m]) => {
        const {
          svg,
          atoms,
          bonds,
          graph,
          geometry,
          depiction,
          hydrogen_reference,
          width,
          height,
          ...record
        } = m;
        return [id, { ...record, atom_count: atoms.length }];
      }),
    ),
  };
}

export const inspectionSections = [
  "report",
  "assets",
  "overview",
  "sources",
  "datasets",
  "views",
  "molecules",
  "annotations",
  "integrals",
  "entities",
  "assignment_alternatives",
];
const collections = [
  "assets",
  "entities",
  "assignment_alternatives",
  "sources",
  "datasets",
  "views",
  "molecules",
  "annotations",
];
const receiptIdLimit = 100;

function idsFor(pkg, field) {
  if (field === "molecules") return [...pkg.molecules.keys()];
  if (field === "datasets") return [...pkg.datasets.keys()];
  if (field === "views") return pkg.views.map((v) => v.id);
  return (pkg.doc[field] ?? []).map((v) => v.id);
}
function countsFor(pkg) {
  return Object.fromEntries(
    collections.map((field) => [field, idsFor(pkg, field).length]),
  );
}

// Validation reports acceptance without echoing any submitted records.
export function validationReceipt(pkg) {
  return {
    valid: true,
    id: pkg.doc.id,
    title: pkg.doc.title,
    revision: pkg.revision,
    counts: { ...countsFor(pkg), integrals: pkg.integrals.size },
    warnings: depictionWarnings(pkg),
  };
}

// Acknowledges submitted records, not a scientific or semantic diff. ID lists are bounded.
export function mutationReceipt(before, after, edit) {
  const changes = {};
  if (edit === undefined || edit.title !== undefined || edit.updates?.some(u => u.target.section === 'report'))
    changes.report = {upserted_ids:[after.doc.id], removed_ids:[], upserted_count:1, removed_count:0, ids_truncated:false};
  for (const field of collections) {
    const previous = new Set(idsFor(before, field));
    const current = idsFor(after, field);
    const submitted =
      edit === undefined
        ? current
        : edit.updates !== undefined
          ? edit.updates.filter(u => u.target.section === field).map(u => u.target.id)
        : field === "views" && edit.view_order !== undefined
          ? edit.view_order
        : field === "molecules"
          ? Object.keys(edit.molecules ?? {})
          : (edit[field] ?? []).map((v) => v.id);
    // Include generated views as well as explicit upserts.
    const upserted = [
      ...new Set([...submitted, ...current.filter((id) => !previous.has(id))]),
    ];
    const present = new Set(current);
    const removed = [...previous].filter((id) => !present.has(id));
    if (upserted.length || removed.length)
      changes[field] = {
        upserted_ids: upserted.slice(0, receiptIdLimit),
        removed_ids: removed.slice(0, receiptIdLimit),
        upserted_count: upserted.length,
        removed_count: removed.length,
        ids_truncated:
          upserted.length > receiptIdLimit || removed.length > receiptIdLimit,
      };
  }
  if (changes.views) {
    const views = new Map(after.views.map(view => [view.id, view]));
    const selections = changes.views.upserted_ids.flatMap(id => {
      const view = views.get(id);
      if (!view || !['line', 'sticks', 'contour', 'heatmap', 'image'].includes(view.kind)) return [];
      return [[id, view.observation_ids === undefined
        ? {mode: 'all'}
        : {mode: 'selected', count: view.observation_ids.length}]];
    });
    if (selections.length) changes.views.observation_selection = Object.fromEntries(selections);
  }
  // Warn only about newly added records with no route to a molecular display.
  // Explicit schemes/collections retain their authored membership.
  const displayed = new Set();
  let annotations;
  for (const view of after.views) {
    if (view.kind === "scheme") {
      for (const id of schemeMoleculeIDs(view)) displayed.add(id);
    } else if (view.kind === "molecules") {
      for (const id of view.molecule_ids) displayed.add(id);
    } else {
      const configured = view.molecule_ids ?? [...after.molecules.keys()];
      for (const id of configured) displayed.add(id);
      // Selecting linked evidence can bring its targets into an enabled selector.
      if (configured.length) {
        // Resolve shared assignments once per receipt, not once per view.
        annotations ??= projectedAnnotations(after);
        for (const annotation of annotations) {
          if (viewDisplaysAnchor(view, annotation.anchor))
            for (const target of annotation.targets ?? [])
              displayed.add(target.molecule_id);
        }
      }
    }
  }
  const hidden = [...after.molecules.keys()].filter(
    (id) => !before.molecules.has(id) && !displayed.has(id),
  );
  const warnings = hidden.length
    ? [
        `${hidden.length} newly added molecule(s) are not included in any molecular display: ${hidden.slice(0, receiptIdLimit).join(", ")}${hidden.length > receiptIdLimit ? " (list truncated)" : ""}. Display them through a view's molecule_ids or scheme molecule items.`,
      ]
    : [];
  for (const [id, m] of after.molecules)
    if (
      m.geometry &&
      before.molecules.has(id) &&
      !before.molecules.get(id).geometry
    )
      warnings.push(
        id +
          ": geometry added. Preserve hydrogen correspondence and review individual-H assignments; coordinates do not resolve assignment ambiguity.",
      );
  const previousWarnings = new Set(depictionWarnings(before));
  warnings.push(...depictionWarnings(after).filter(warning => !previousWarnings.has(warning)));
  return {
    id: after.doc.id,
    revision: after.revision,
    counts: countsFor(after),
    changes,
    warnings,
  };
}

// Counts describe authored records, not peak detection or scientific completeness.
function annotationCountsByDataset(pkg) {
  const counts = new Map([...pkg.datasets.keys()].map((id) =>
    [id, { observation_count: 0, integral_count: 0 }]));
  for (const annotation of pkg.doc.annotations ?? []) {
    const count = counts.get(annotation.anchor.dataset_id);
    if (count) {
      count.observation_count++;
      if (annotation.integral) count.integral_count++;
    }
  }
  return counts;
}

// Annotation scopes compose after explicit record IDs and before pagination.
function filterInspectionAnnotations(pkg, records, {section, entity_ids, molecule_id, view_id, query}) {
  if (molecule_id !== undefined) {
    requireValue(section === "annotations", "molecule_id is only supported for annotations");
    requireValue(typeof molecule_id === "string" && pkg.molecules.has(molecule_id), "Unknown molecule_id");
    const matched = new Set(projectedAnnotations(pkg)
      .filter(a => (a.targets ?? []).some(t => t.molecule_id === molecule_id))
      .map(a => a.id));
    records = records.filter(a => matched.has(a.id));
  }
  if (entity_ids !== undefined) {
    const known = new Set((pkg.doc.entities ?? []).map(e => e.id));
    requireValue(section === "annotations", "entity_ids is only supported for annotations");
    requireValue(Array.isArray(entity_ids) && entity_ids.length > 0 && entity_ids.length <= 100 && entity_ids.every(id => known.has(id)), "entity_ids must name between 1 and 100 existing entities");
    const selected = new Set(entity_ids);
    records = records.filter(a => (a.entities ?? []).some(link => selected.has(link.entity_id)));
  }
  if (view_id !== undefined || query !== undefined) {
    requireValue(section === "annotations", "view_id and query are only supported for annotations");
    if (view_id !== undefined) {
      const view = pkg.views.find(v => v.id === view_id);
      requireValue(view, "Unknown view_id");
      requireValue(view.kind === "image" || view.kind === "table" || Array.isArray(view.series), "view_id must name a spectrum, image or table view");
      records = records.filter(a => viewDisplaysAnchor(view, a.anchor));
    }
    if (query !== undefined) {
      requireValue(typeof query === "string" && query.trim().length > 0, "query must be a nonblank string");
      const terms = query.trim().toLowerCase().split(/\s+/);
      records = records.filter(a => {
        const text = [a.title, a.summary, a.explanation, a.context]
          .filter(value => typeof value === "string").map(value => value.toLowerCase())
          .concat(detailsSearchValues(a.details));
        return terms.every(term => text.some(value => value.includes(term)));
      });
    }
  }
  return records;
}

// Select from sanitized page records, never from the raw package payloads.
function selectInspectionFields(records, fields) {
  if (fields === undefined) return {records};
  const selected = [...new Set(["id", ...fields])];
  return {
    fields: selected,
    unavailable_fields: fields.filter(field => !records.some(record => Object.hasOwn(record, field))),
    records: records.map(record => Object.fromEntries(selected
      .filter(field => Object.hasOwn(record, field))
      .map(field => [field, record[field]]))),
  };
}

// Filter before returning metadata; browser /session continues to receive its full rendering payload.
export function inspectPage(pkg, options = {}) {
  const {
    section = "overview",
    ids,
    entity_ids,
    molecule_id,
    dataset_id,
    view_id,
    query,
    fields,
    include_curve_points,
    offset = 0,
    limit = 20,
    expected_revision,
  } = options;
  requireValue(
    inspectionSections.includes(section),
    "Unknown inspection section",
  );
  requireValue(
    Number.isInteger(offset) && offset >= 0,
    "offset must be a nonnegative integer",
  );
  requireValue(
    Number.isInteger(limit) && limit >= 1 && limit <= 100,
    "limit must be between 1 and 100",
  );
  requireValue(
    expected_revision === undefined || expected_revision === pkg.revision,
    "Revision conflict; inspect the current report before continuing",
  );
  requireValue(
    ids === undefined ||
      (Array.isArray(ids) &&
        ids.length > 0 &&
        ids.length <= 100 &&
        ids.every(
          (id) => typeof id === "string" && /^(?!\.{1,2}$)[\w.-]+$/.test(id),
        )),
    "ids must contain between 1 and 100 record IDs",
  );
  requireValue(
    fields === undefined || (
      Array.isArray(fields) && fields.length > 0 && fields.length <= 32 &&
      new Set(fields).size === fields.length &&
      fields.every(field => typeof field === "string" && /^[A-Za-z_][A-Za-z0-9_-]{0,127}$/.test(field))
    ),
    "fields must contain 1–32 distinct top-level field names; nested paths are not supported",
  );
  requireValue(
    include_curve_points === undefined || (section === "annotations" && typeof include_curve_points === "boolean"),
    "include_curve_points must be a boolean and is only supported for annotations",
  );
  let records;
  switch (section) {
    case "report": {
      records = [Object.fromEntries(['id','title','summary','explanation','context','details']
        .filter(field => pkg.doc[field] !== undefined).map(field => [field, pkg.doc[field]]))];
      break;
    }
    case "overview":
      records = pkg.views;
      break;
    case "views":
      records = pkg.views;
      break;
    case "datasets":
      records = [...pkg.datasets.values()];
      break;
    case "molecules":
      records = [...pkg.molecules.entries()].map(([id, m]) => ({ ...m, id }));
      break;
    case "integrals":
      records = [...pkg.integrals.values()];
      break;
    case "assets":
      records = pkg.assets;
      break;
    default:
      records = pkg.doc[section] ?? [];
  }
  const recordId = (record) => record.id;
  if (ids !== undefined) {
    const known = new Set(records.map(recordId));
    const unknown = [...new Set(ids.filter(id => !known.has(id)))];
    const shown = unknown.slice(0, 5).map(id => id.length > 128 ? id.slice(0, 125) + "..." : id);
    requireValue(
      unknown.length === 0,
      `Unknown IDs in ${section}: ${shown.join(", ")}${unknown.length > 5 ? ` (+${unknown.length - 5} more)` : ""}`,
    );
    const selected = new Set(ids);
    records = records.filter((record) => selected.has(recordId(record)));
  }
  if (dataset_id !== undefined) {
    requireValue(section === "annotations" || section === "views", "dataset_id is only supported for annotations and views");
    requireValue(typeof dataset_id === "string" && pkg.datasets.has(dataset_id), "Unknown dataset_id");
    records = records.filter(record => section === "views"
      ? record.kind === "table" ? record.dataset_id === dataset_id : record.series?.some(series => series.dataset_id === dataset_id)
      : record.anchor.dataset_id === dataset_id);
  }
  records = filterInspectionAnnotations(pkg, records, {section, entity_ids, molecule_id, view_id, query});
  const total = records.length;
  const datasetCounts = ["overview", "datasets"].includes(section)
    ? annotationCountsByDataset(pkg) : null;
  records = records.slice(offset, offset + limit).map((record) => {
    if (section === "overview") {
      const { id, title, kind } = record;
      const result = { id, title, kind, ...(record.group_path !== undefined ? {group_path:record.group_path} : {}) };
      if (kind === 'image') {
        result.observation_count = (pkg.doc.annotations || []).filter(a => a.anchor.asset_id === record.asset_id).length;
      } else if (kind !== "molecules" && kind !== "scheme") {
        result.observation_count = 0;
        result.integral_count = 0;
        for (const datasetId of new Set(record.kind === "table" ? [record.dataset_id] : record.series.map((s) => s.dataset_id))) {
          const count = datasetCounts.get(datasetId);
          result.observation_count += count.observation_count;
          result.integral_count += count.integral_count;
        }
      }
      return result;
    }
    if (section === "annotations" && entity_ids !== undefined) {
      const dataset = pkg.datasets.get(record.anchor.dataset_id);
      return { ...record, ...(dataset ? {dataset_label: dataset.label ?? pkg.views.find(v => v.dataset_id === dataset.id || v.series?.some(s => s.dataset_id === dataset.id))?.title ?? dataset.id} :
        {image_label:pkg.views.find(v => v.kind === 'image' && v.asset_id === record.anchor.asset_id)?.title ?? record.anchor.asset_id}) };
    }
    if (section === "assets") {
      return assetMetadata(record);
    }
    if (section === "datasets") {
      const { data, ...metadata } = record;
      return {
        ...metadata,
        ...datasetCounts.get(record.id),
        ...(record.kind === "table" ? {row_count:data.rows.length} : {lengths: Object.fromEntries(
          Object.entries(metadata.lengths ?? {}).map(([key, length]) => [key, length]),
        )}),
      };
    }
    if (section === "molecules") {
      const {
        svg,
        atoms,
        bonds,
        graph,
        geometry,
        depiction,
        hydrogen_reference,
        width,
        height,
        ...metadata
      } = record;
      return { ...metadata, atom_count: atoms.length };
    }
    if (section === "integrals") {
      const { x, cumulative, absoluteArea, ...metadata } = record;
      return metadata;
    }
    if (section === "views") return inspectedView(record);
    return record;
  });
  const selected = selectInspectionFields(records, fields);
  const omitted_fields = [];
  if (section === "annotations" && !include_curve_points) {
    selected.records = selected.records.map(record => {
      if (!record.integral || !Object.hasOwn(record.integral, "curve")) return record;
      const {curve, ...integral} = record.integral;
      omitted_fields.push({id: record.id, fields: ["integral.curve"]});
      return {...record, integral};
    });
  }
  return {
    id: pkg.doc.id,
    title: pkg.doc.title,
    ...reportDates(pkg.doc),
    revision: pkg.revision,
    counts: {
      ...countsFor(pkg),
      integrals: pkg.integrals.size,
    },
    section,
    ...selected,
    ...(section === "annotations" ? {omitted_fields} : {}),
    total,
    offset,
    limit,
    next_offset:
      offset + records.length < total ? offset + records.length : null,
  };
}
