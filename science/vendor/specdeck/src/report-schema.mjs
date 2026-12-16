import {RECORD_ID_PATTERN, invalidIDMessage} from './id-diagnostics.mjs';
import {REPORT_FORMAT, REPORT_SCHEMA_VERSION} from './data-contract.mjs';
import {tableDataset, tableAnchor, tableArea, tableQuery} from './table-schema.mjs';
export {tableDataset, tableAnchor, tableArea, tableQuery};
import {z, ZodError} from 'zod';
import {details, context} from './details-schema.mjs';
import {depiction} from './depiction-schema.mjs';
export {depiction};
import {schemeFields} from './scheme-schema.mjs';
import {assetInput, reportAsset} from './asset-schema.mjs';
import {LINE_PATTERNS, TRACE_PALETTES, COLOR_SCALES, HEX_COLOR} from '../web/plot-style.mjs';
import {MAX_GROUP_DEPTH, MAX_GROUP_LABEL} from '../web/view-group-model.mjs';

// Authoring and saved records have explicit fields. Supporting metadata belongs
// in details. Partial content checks below deliberately inspect only their subset.
const id = z.string().regex(RECORD_ID_PATTERN, {error: issue => invalidIDMessage(issue.input)});
const record = z.strictObject({ id, context, details: details.optional() });
const axis = z
  .strictObject({
    label: z.string(),
    unit: z.string().nullable(),
    quantity: z.string().optional(),
  });
const array = z.union([
  z.strictObject({blob:z.string().regex(/^sha256:[a-f0-9]{64}$/),dtype:z.enum(["float64-le","float32-le"]),length:z.number().int().positive(),nulls:z.string().regex(/^sha256:[a-f0-9]{64}$/).optional()}),
  z.array(z.number().nullable()),
  z.strictObject({
    file: z.string(),
    dtype: z.enum(["float64-le", "float32-le"]),
    length: z.number().int().positive(),
    sha256: z.string().optional(),
    nulls: z.strictObject({file: z.string(), sha256: z.string().optional()}).optional(),
  }),
]);
const spectralDataset = z
  .strictObject({
    id,
    context, details: details.optional(),
    kind: z.enum(["trace", "grid"]),
    source_ids: z.array(id),
    label: z.string().optional().describe("Dataset label used in inspection; does not set the view title."),
    axes: z.strictObject({ x: axis, y: axis, z: axis.optional() }),
    data: z.strictObject({ x: array, y: array, z: array.optional() }),
  });
// Loading validates numerical contents separately. Do not clone or walk large
// in-memory arrays again just to check record keys and metadata.
const loadedArray = z.union([z.custom(v=>Array.isArray(v)||ArrayBuffer.isView(v)), ...array.options.filter(s=>!(s instanceof z.ZodArray))]);
const structuralDataset = spectralDataset.extend({data:z.strictObject({x:loadedArray,y:loadedArray,z:loadedArray.optional()})});
const dataset = z.discriminatedUnion('kind',[spectralDataset, tableDataset]);
const molecularGraph = z.strictObject({
  atoms: z.array(z.strictObject({id, element:z.string(), charge:z.number().int().optional(),
    isotope:z.number().int().nonnegative().optional(), radicals:z.number().int().nonnegative().optional(),
    map_number:z.number().int().nonnegative().optional(), stereo:z.enum(['cw','ccw']).optional()})).min(1),
  bonds: z.array(z.strictObject({atoms:z.array(id).length(2),order:z.string(),stereo:z.string().optional(),stereo_atoms:z.array(id).length(2).optional()})),
  stereo_groups:z.array(z.strictObject({type:z.enum(['absolute','or','and']),atom_ids:z.array(id).min(1)})).optional(),
});
const moleculeFields = z
  .strictObject({
    smiles: z
      .string()
      .min(1)
      .optional()
      .describe(
        "SMILES/CXSMILES defining molecular identity. Use update_records for metadata, group, depiction or geometry edits.",
      ),
    title: z.string().optional().describe("Short molecule name or identifier for display."),
    summary: z.string().max(2000).optional().describe("Optional short scientific takeaway, shown in the molecule explanation card."),
    explanation: z.string().optional().describe("Optional concise molecule-level interpretation or qualification, available in molecule galleries and reaction schemes."),
    context, details: details.optional(),
    graph: molecularGraph.optional().describe("Runtime-generated molecular graph; preserve unchanged when importing or replacing a saved report."),
    hydrogen_reference: z.record(id,z.union([z.literal(-1),z.literal(1)])).optional().describe("Runtime-generated hydrogen correspondence; preserve unchanged when importing or replacing a saved report."),
    groups: z
      .record(
        id,
        z.strictObject({
          label: z.string().optional(),
          atom_ids: z.array(id).min(1),
        }),
      )
      .optional(),
    depiction: depiction.optional().describe("Optional custom 2D depiction. Use only when automatic depiction cannot clearly communicate the intended structure or conformation. Preserves molecular identity and evidence links; does not alter 3D geometry."),
    geometry: z
      .strictObject({
        unit: z.literal("angstrom"),
        method: z.string().min(1),
        coordinates: z.record(id, z.array(z.number()).length(3)),
      })
      .nullable()
      .optional(),
  });
const retiredFields = fields => (record, ctx) => {
  for (const field of fields) if (Object.hasOwn(record, field))
    ctx.addIssue({code:'custom', path:[field], message:'Removed field; use ' + (field === 'label' ? 'title' : 'summary')});
};
const molecule = moleculeFields.superRefine(retiredFields(['label', 'text']));
const moleculeContent = moleculeFields.pick({title:true, summary:true, explanation:true, context:true, details:true}).passthrough().superRefine(retiredFields(['label', 'text']));
const moleculeUpdate = molecule.safeExtend({smiles: z.string().min(1)}).refine(
  (m) =>
    !["graph", "atoms", "bonds", "hydrogen_reference"].some((k) =>
      Object.hasOwn(m, k),
    ),
  "Structural input is SMILES/CXSMILES; use inspected IDs only for groups, depiction and geometry",
);
const target = z.strictObject({
  molecule_id: id,
  atom_ids: z.array(id).min(1).optional(),
  group_id: id
    .optional()
    .describe("Named atom group; use instead of atom_ids."),
});
const entityLink = z.strictObject({
  entity_id: id,
  axis: z.enum(["x", "y", "z"]).optional(),
});
const entity = z
  .strictObject({
    id,
    context, details: details.optional(),
    label: z.string().optional(),
    kind: z.string().min(1).optional().describe("Open descriptive kind; no registration or kind-specific behaviour."),
    assignment: z
      .strictObject({
        mode: z.enum(["exact", "collective", "ambiguous"]),
        targets: z.array(target).min(1),
      })
      .optional(),
  });
const assignmentAlternative = z
  .strictObject({
    id,
    context, details: details.optional(),
    label: z.string().optional(),
    alternatives: z
      .array(z.array(z.strictObject({ entity_id: id, target: target.describe("One candidate atom or atom set (atom_ids or group_id). All atoms in this target are assigned together within this possibility.") })).min(1))
      .min(2),
  });
const integralNormalization = z.union([
  z.strictObject({
    mode: z.literal("reference").optional(),
    reference_id: id,
    value: z.number().positive(),
    unit: z.string().min(1),
    description: z.string().min(1),
  }),
  z.strictObject({
    mode: z.literal("provided"),
    value: z.number(),
    unit: z.string().min(1),
    description: z.string().min(1),
  }),
]);
const integral = z.union([
  z.strictObject({
    mode: z.literal("computed").nullable().optional(),
    baseline: z.union([
      z.strictObject({kind: z.literal("none")}),
      z.strictObject({kind: z.literal("constant"), value: z.number()}),
      z.strictObject({kind: z.literal("linear"), y: z.array(z.number()).length(2)
        .describe("Baseline values at low x and high x, regardless of display direction.")}),
    ]),
    method: z.literal("trapezoid").optional(),
    normalization: integralNormalization.optional(),
  }),
  z.strictObject({
    mode: z.literal("provided"),
    area: z.number(),
    area_unit: z.string().nullable(),
    method: z.string().min(1),
    curve: z.strictObject({
      x: z.array(z.number()).min(2),
      cumulative: z.array(z.number()).min(2),
    }).optional().describe("Optional matching arrays in source x and area units; endpoint change must equal area. Omit for scalar-only results."),
    normalization: integralNormalization.optional(),
  }),
]).describe("Optional measurement of an x-only trace-region observation. Diamond and curve select the same record; atom assignments are optional. Default computed mode uses signed trapezoids with an explicit baseline; provided mode accepts external results. Store supporting method notes and provenance in the observation’s details.integral.");
const annotationFields = z
  .strictObject({
    id,
    title: z.string().min(1).refine(v => v.trim().length > 0).describe("Chemist-facing headline stating the main finding, including essential uncertainty."),
    summary: z.string().min(1).refine(v => v.trim().length > 0).describe("Compact key measurements or evidence, displayed in bold. Plain text; line breaks are preserved."),
    explanation: z.string().min(1).refine(v => v.trim().length > 0).optional().describe("Optional interpretation or essential qualification, displayed below summary. Avoid repeating title or summary."),
    context, details: details.optional(),
    anchor: z.union([z.strictObject({
      dataset_id: id,
      kind: z.enum(["point", "region"]),
      coordinates: z.strictObject({
        x: z.array(z.number()).min(1).max(2),
        y: z.array(z.number()).min(1).max(2).optional(),
      }),
    }).strict(), z.strictObject({
      asset_id: id,
      kind: z.enum(['point', 'region']),
      coordinates: z.strictObject({x:z.array(z.number().min(0).max(1)).min(1).max(2),y:z.array(z.number().min(0).max(1)).min(1).max(2)}).strict(),
    }).strict(), tableAnchor]).describe('Spectral anchor: dataset coordinates. Image anchor: asset_id and normalized x/y in [0,1], origin top-left, y downward. Point uses one value per axis; region uses two bounds. Table anchor: stable row/column areas.'),
    classification: z.enum(["unclassified", "analyte", "non-analyte"]).optional().describe(
      "`analyte`: signals attributed to the analyte (teal). `non-analyte`: recognised solvents or impurities, even if unidentified (red slash). `unclassified`: experimental artifacts, signals with unresolved roles, or expected signals not observed (grey dot; default). Independent of atom-assignment certainty. Apply consistently across spectra; revise as evidence changes.",
    ),
    marker: z
      .strictObject({
        placement: z.enum(["auto", "above", "below", "at"]).optional().describe(
          "For 1D signals choose above for upward peaks or below for downward troughs, even when intensities remain positive (e.g. IR transmittance). Regions use the displayed upper/lower extremum; points use the nearest sample. Auto follows sign relative to zero; at removes the offset. No visual tuning is needed.",
        ),
      })
      .strict()
      .optional()
      .describe(
        "Optional diamond placement relative to the trace or explicit anchor coordinates; changes presentation only.",
      ),
    integral: integral.optional(),
    targets: z.array(target).min(1).optional(),
    entities: z.array(entityLink).optional(),
  });
const annotation = annotationFields.superRefine(retiredFields(['text']));
const annotationContent = annotationFields.pick({title:true, summary:true, explanation:true, context:true, details:true}).passthrough().superRefine(retiredFields(['text']));
const plotStyle = z.strictObject({
  color: z.string().regex(HEX_COLOR).optional(),
  line_style: z.enum(Object.keys(LINE_PATTERNS)).optional(),
  line_width: z.number().positive().max(10).optional().describe("CSS pixels. Prefer the default; override only for a specific readability need or user request."),
}).strict();
const displayAxis = z
  .strictObject({
    direction: z.enum(["ascending", "descending"]).optional(),
    scale: z.enum(["linear", "log"]).optional(),
    range: z.array(z.number()).length(2).optional().describe("Initial and reset display range [low, high], in displayed axis units before logarithms. Reuse existing datasets for focused views; data and annotations are unchanged."),
    show_ticks: z.boolean().optional(),
    include_zero: z.boolean().optional(),
  });
const viewBase = {
  summary: z.string().max(2000).optional().describe("Optional short scientific takeaway, shown in the view explanation card."),
  explanation: z.string().max(20000).optional().describe("Optional view-level interpretation, reasoning or caveats, available from the information button in the bottom evidence panel."),
  context, details: details.optional(),
  group_path: z.array(z.string().min(1).max(MAX_GROUP_LABEL).refine(s => s.trim() === s && s.trim().length > 0, "Use nonblank labels without surrounding whitespace")).max(MAX_GROUP_DEPTH).optional().describe("Optional navigation path, outermost first; free labels such as sample, condition or technique. Tabs appear only in their assigned group. Omit `group_path` or use `[]` to leave a tab ungrouped. In grouped reports, ungrouped tabs are accessible through Overview in the group menu. Visible tabs follow the report's views order. Does not change evidence links."),
  id,
  title: z
    .string()
    .min(1)
    .describe(
      "Short human-readable tab name. Lead spectral titles with the experiment, e.g. ¹H NMR or NOESY; add known sample/condition details only to distinguish views. Keep source filenames in provenance; do not invent identities.",
    ),
};
const observationIds = z.array(id).refine(ids => new Set(ids).size === ids.length, 'observation_ids must be distinct').optional()
  .describe('Observation IDs to display on this spectrum, image or table. Omitted: all; []: none; listed IDs: fixed subset, including integrals. Evidence remains accessible. Newly added observations are not included automatically in an explicit list.');
const viewFields = z.discriminatedUnion("kind", [
  z.strictObject({...viewBase, kind:z.literal("table"),dataset_id:id,observation_ids:observationIds,molecule_ids:z.array(id).optional()}),
  z.strictObject({...viewBase, kind:z.literal('image'), asset_id:id, observation_ids:observationIds,
    alt:z.string().min(1).describe('Description of the displayed image.'),
    molecule_ids:z.array(id).optional().describe('Optional molecules beside the image; omitted means all, [] hides the panel.'),
  }).strict().describe('For supplied scientific figures or specialised renderings, not agent-drawn substitutes for spectra, plots or reaction schemes.'),
  z
    .strictObject({
      ...viewBase,
      kind: z.enum(["line", "sticks", "contour", "heatmap"]),
      observation_ids: observationIds,
      series: z
        .array(z.strictObject({ dataset_id: id, label: z.string().optional(),
          display: z.strictObject({ y_scale: z.number().positive().optional(), y_offset: z.number().optional() }).strict().optional().describe("Display y = source y × y_scale + y_offset (defaults 1, 0). Line/stick views with linear y only; each dataset once. Data, annotations and integrals retain source coordinates."),
          style: plotStyle.optional().describe("Optional line/stick colour, pattern and width overrides. Defaults use the view palette and solid lines; monochrome varies patterns.") }))
        .min(1),
      molecule_ids: z
        .array(id)
        .optional()
        .describe(
          "Molecules offered beside this spectrum; omitted means all, [] hides the panel.",
        ),
      x: displayAxis.optional(),
      y: displayAxis.optional(),
      navigation: z.enum(["x", "xy"]).optional(),
      contour_levels: z.array(z.number()).optional(),
      palette: z.enum(Object.keys(TRACE_PALETTES)).optional().describe("Line/stick palette; default specdeck."),
      color_scale: z.union([z.enum(Object.keys(COLOR_SCALES)), z.array(z.string().regex(HEX_COLOR)).min(2).max(32)]).optional().describe("Heatmap scale or equally spaced #RRGGBB stops. Default teal for nonnegative data, rose-teal for signed data. Signed range is centred at zero."),
      contour_style: z.strictObject({positive: plotStyle.optional(), negative: plotStyle.optional()}).strict().optional().describe("Contour sign overrides; defaults remain solid black positive and red negative."),
    })
    ,
  z
    .strictObject({
      ...viewBase,
      kind: z.literal("molecules"),
      representation: z.enum(["2d", "3d"]).optional().describe("Defaults to 2D. Set \"3d\" only when the user explicitly requests interactive 3D. Requires stored geometry; supplying geometry alone does not enable 3D display."),
      molecule_ids: z
        .array(id)
        .min(1)
        .describe("Existing molecule IDs to display, in order."),
    })
    ,
  z
    .strictObject({
      ...viewBase,
      kind: z.literal("scheme"),
      ...schemeFields,
    })
    ,
]);
const view = viewFields.superRefine(retiredFields(['label', 'text']));
const viewContent = z.object(viewBase).pick({title:true, summary:true, explanation:true, context:true, details:true}).passthrough().superRefine(retiredFields(['label', 'text']));
const report = z
  .strictObject({
    format: z.literal(REPORT_FORMAT),
    schema_version: z.literal(REPORT_SCHEMA_VERSION),
    created_at: z.iso.datetime().nullable().optional().describe("Runtime-managed report creation time in UTC; null if unknown."),
    updated_at: z.iso.datetime().nullable().optional().describe("Runtime-managed time of the last saved content change in UTC; null if unknown."),
    summary: z.string().max(2000).optional().describe('Optional short report-wide finding or answer to the scientific question, intended for human reading.'),
    explanation: z.string().max(20000).optional().describe('Optional report-wide interpretation, supporting reasoning and limitations, intended for human reading on demand.'),
    context,
    details: details.optional(),
    assets: z.array(reportAsset).max(100).optional(),
    id,
    title: z.string().min(1),
    sources: z.array(record).optional(),
    datasets: z.array(dataset).optional(),
    molecules: z.record(z.string(), molecule).optional(),
    views: z.array(view).min(1),
    annotations: z.array(annotation).optional(),
    entities: z.array(entity).optional(),
    assignment_alternatives: z.array(assignmentAlternative).optional(),
  });

// Authoring input may omit the header; persisted reports always require it.
const reportInput = report.extend({
  format: report.shape.format.optional().describe("Omit with schema_version for newly authored content; preserve on exported reports."),
  schema_version: report.shape.schema_version.optional().describe("Supplied by SpecDeck for newly authored content; preserve with format on exported reports."),
});

const reportStructure = report.extend({datasets:z.array(z.discriminatedUnion('kind',[structuralDataset,tableDataset])).optional()});
const reportContent = report.pick({title:true, summary:true, explanation:true, context:true, details:true}).passthrough();

// Updates address existing records, never arbitrary JSON paths.
const recordTarget = z.union([
  z.strictObject({section: z.literal('report')}),
  z.strictObject({section: z.enum(['sources', 'datasets', 'views', 'molecules', 'annotations', 'entities', 'assignment_alternatives', 'assets']), id}),
]);
const fieldName = z.string().min(1).refine(k => !/[.\[\]*]/.test(k) && !['__proto__', 'constructor', 'prototype'].includes(k), 'Use a direct top-level field name');
const recordUpdate = z.strictObject({
  target: recordTarget.describe('Existing record. Report: title, summary, explanation, context and details. Molecules: metadata/groups/depiction/geometry, not structure. Datasets/sources: metadata, not numerical data. Assets: context/details only. IDs and view/dataset kinds cannot change.'),
  set: z.record(fieldName, z.unknown()).optional().describe('Complete values for declared top-level fields. Omitted fields are preserved; objects and arrays are replaced, not merged.'),
  unset: z.array(fieldName).optional().describe('Top-level optional fields to remove. Use ["context"] to clear background context or ["details"] to clear supporting metadata.'),
}).superRefine((v, ctx) => {
  const keys = Object.keys(v.set ?? {}), unset = v.unset ?? [];
  if (!keys.length && !unset.length) ctx.addIssue({code:'custom', message:'Supply at least one field in set or unset'});
  if (new Set(unset).size !== unset.length) ctx.addIssue({code:'custom', path:['unset'], message:'Duplicate unset fields'});
  if (unset.some(k => keys.includes(k))) ctx.addIssue({code:'custom', message:'A field cannot occur in both set and unset'});
});
const recordUpdates = z.strictObject({updates: z.array(recordUpdate).min(1).max(1000)}).superRefine(({updates}, ctx) => {
  const seen = new Set();
  updates.forEach(({target}, i) => {
    const key = JSON.stringify([target.section, target.id]);
    if (seen.has(key)) ctx.addIssue({code:'custom', path:['updates',i,'target'], message:'Each target may occur only once per batch'});
    seen.add(key);
  });
});

// Dataset fragments and complete prepared packages share these record schemas.
const datasetPayload = z.strictObject({
  datasets: z.array(dataset).min(1),
  sources: z.array(record).optional(),
  views: z.array(view).optional(),
});

export {reportStructure, reportContent, moleculeContent, annotationContent, viewContent, recordUpdates, reportAsset, datasetPayload, z, ZodError, id, record, dataset, molecule, moleculeUpdate, entity, assignmentAlternative, annotation, view, report, reportInput, assetInput};
