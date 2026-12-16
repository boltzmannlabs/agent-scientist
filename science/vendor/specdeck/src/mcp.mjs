import {exportHTML} from './html-export.mjs';
import {exportHTMLCollection} from './html-collection.mjs';
import {RELEASE_VERSION} from './release-version.mjs';
import {readRegularFile} from './file-input.mjs';
import {tableQuery} from './report-schema-bundle.mjs';
import {recordUpdates, datasetPayload, z, id, molecule, moleculeUpdate, entity, assignmentAlternative, annotation, view, report, reportInput, assetInput} from './report-schema-bundle.mjs';
import {resolveAssets} from './assets.mjs';
import {renderSchemeSVG} from '../web/scheme-svg.mjs';
import {createViewLinker} from './view-navigation.mjs';
import { specdeckIcon } from "./branding.mjs";
import { library, registerNativeUI, renderMetadata } from "./native-ui.mjs";
import {quotedID} from './id-diagnostics.mjs';
import { errorDetails } from "./errors.mjs";
import {strictToolInput} from "./tool-input.mjs";
import { prepareSpectra } from "./preparation.mjs";
import fs from "node:fs/promises";
import path from "node:path";
import { McpServer } from "@modelcontextprotocol/server";
import { StdioServerTransport } from "@modelcontextprotocol/server/stdio";
import { readReportInput } from "./viewer-client.mjs";
import {
  requireValue,
} from "./package.mjs";
import {depictionWarnings} from './depiction-warnings.mjs';
import { inspectionSections, validationReceipt } from "./report-operations.mjs";
import { INLINE_BYTES } from './dataset-inspection.mjs';

const input = {
  package_path: z
    .string()
    .optional()
    .describe("Absolute authored-report or exported-package JSON path; binary arrays resolve beside it."),
  report: reportInput
    .optional()
    .describe(
      "Inline report, alternative to package_path. At least one explicit view is required. Omit format and schema_version for newly authored content; SpecDeck supplies them.",
    ),
  base_dir: z
    .string()
    .optional()
    .describe("Absolute base for inline array file descriptors."),
};
const session = {
  report_id: z
    .string()
    .regex(/^[a-f0-9]{24}$/)
    .describe(
      "Persistent report_id returned by open_report or list_reports; independent of any viewer.",
    ),
};
const mutation = {
  ...session,
  expected_revision: z
    .string()
    .describe(
      "Revision from the most recent inspection or successful update; stale updates are rejected.",
    ),
};
const atomResult = z
  .object({
    id,
    element: z.string(),
    charge: z.number(),
    isotope: z.number(),
    map_number: z.number(),
    hydrogens: z.number(),
    bonded_to: z.array(id),
    x: z.number(),
    y: z.number(),
    visible: z.boolean(),
  })
  .passthrough();
const moleculeResult = z
  .object({
    id,
    smiles: z.string(),
    title: z.string(),
    fingerprint: z.string(),
    formula: z.string(),
    canonical_smiles: z.string(),
    graph: z
      .object({
        atoms: z.array(z.object({ id, element: z.string() }).passthrough()),
        bonds: z.array(
          z
            .object({ atoms: z.array(id).length(2), order: z.string() })
            .passthrough(),
        ),
      })
      .passthrough(),
    atoms: z.array(atomResult),
    bonds: z.array(
      z
        .object({ atoms: z.array(id).length(2), order: z.string() })
        .passthrough(),
    ),
  })
  .passthrough();
const reportResult = z
  .object({
    id: z.string(),
    title: z.string(),
    revision: z.string(),
    views: z.array(
      z
        .object({ id: z.string(), title: z.string(), kind: z.string() })
        .passthrough(),
    ),
    datasets: z.array(z.object({ id: z.string() }).passthrough()),
    molecules: z.record(
      z.string(),
      z.object({ smiles: z.string(), atom_count: z.number() }).passthrough(),
    ),
  })
  .passthrough();
const counts = z.record(z.string(), z.number().int().nonnegative());
const mutationResult = z.object({
  id: z.string(),
  revision: z.string(),
  counts,
  changes: z.record(
    z.string(),
    z.object({
      upserted_ids: z.array(z.string()),
      removed_ids: z.array(z.string()),
      upserted_count: z.number().int(),
      removed_count: z.number().int(),
      ids_truncated: z.boolean(),
      observation_selection: z.record(z.string(), z.discriminatedUnion('mode', [
        z.object({mode: z.literal('all')}),
        z.object({mode: z.literal('selected'), count: z.number().int().nonnegative()}),
      ])).optional(),
    }),
  ),
  warnings: z.array(z.string()),
});
const inspectionResult = z.object({
  created_at:z.iso.datetime().nullable(),
  updated_at:z.iso.datetime().nullable(),
  id: z.string(),
  title: z.string(),
  revision: z.string(),
  counts,
  section: z.enum(inspectionSections),
  fields: z.array(z.string()).optional().describe("Present only for partial reads; includes the always-returned id."),
  unavailable_fields: z.array(z.string()).optional().describe("Requested fields absent from every record on this page; may be optional, misspelled or excluded. Does not establish absence elsewhere in the report."),
  omitted_fields: z.array(z.object({id: z.string(), fields: z.array(z.string())})).optional(),
  records: z.array(z.record(z.string(), z.unknown())),
  total: z.number().int(),
  offset: z.number().int(),
  limit: z.number().int(),
  next_offset: z.number().int().nullable(),
});
const dataPath = z
  .string()
  .min(1)
  .optional()
  .describe(
    "Absolute local JSON fragment path, alternative to inline records. Put the same payload fields in the file; omit report_id and expected_revision. Do not combine with inline payload fields.",
  );
const moleculePayload = z
  .object({
    molecules: z
      .record(z.string(), moleculeUpdate)
      .refine((v) => Object.keys(v).length > 0, "Nonempty molecules required"),
    views: z.array(view).optional(),
  })
  .strict();
const evidencePayload = z
  .object({
    entities: z.array(entity).optional(),
    assignment_alternatives: z.array(assignmentAlternative).optional(),
    annotations: z.array(annotation).optional(),
  })
  .strict();
const viewPayload = z.object({
  assets: z.array(assetInput).max(100).optional(),
  views: z.array(view).min(1).optional(),
  view_order: z.array(id).min(1).optional().describe(
    "All resulting view IDs exactly once, in desired order. Applied after view updates; omit to retain existing order and append new views.",
  ),
}).strict().refine(v => v.views !== undefined || v.view_order !== undefined, "Supply views or view_order");
const annotationPayload = z
  .object({ annotations: z.array(annotation).min(1) })
  .strict();

// File and inline payloads take exactly the same validation path before any viewer mutation.
async function readUpdate(args, schema, { preparedReport = false } = {}) {
  const inline = Object.fromEntries(
    Object.keys(schema.shape)
      .filter((key) => args[key] !== undefined)
      .map((key) => [key, args[key]]),
  );
  let payload = inline;
  if (args.data_path !== undefined) {
    requireValue(
      Object.keys(inline).length === 0,
      "Supply data_path OR inline records, not both",
    );
    requireValue(path.isAbsolute(args.data_path), "data_path must be absolute");
    payload = JSON.parse(await readRegularFile(await fs.realpath(args.data_path),{field:'Update JSON',encoding:'utf8'}));
    // prepare_spectra returns a complete package; write_datasets consumes only its
    // datasets, sources and views, as with the corresponding inline fragment.
    if (preparedReport && payload?.format !== undefined) {
      const document = report.parse(payload);
      payload = Object.fromEntries(Object.keys(schema.shape)
        .filter(key => document[key] !== undefined).map(key => [key, document[key]]));
    }
  }
  return schema.parse(payload);
}
const server = new McpServer(
  {
    name: "specdeck",
    title: "SpecDeck",
    version: RELEASE_VERSION,
    icons: [specdeckIcon],
  },
  {
    instructions:
      "Use SpecDeck to create, explore and revise interactive chemical reports. Reports can combine data, molecular structures and interpretations, with evidence links connecting observations across experiments and to molecular targets.",
  },
);
function tool(
  name,
  title,
  description,
  inputSchema,
  handler,
  {
    read = false,
    destructive = false,
    idempotent = true,
    open = false,
    resultSchema = reportResult,
    meta,
    checkResponse,
  } = {},
) {
  server.registerTool(
    name,
    {
      title,
      description,
      _meta: meta,
      inputSchema: strictToolInput(z.object(inputSchema)),
      outputSchema: z.object({ result: resultSchema }),
      annotations: {
        readOnlyHint: read,
        destructiveHint: destructive,
        idempotentHint: idempotent,
        openWorldHint: open,
      },
    },
    async (args) => {
      try {
        const result = await handler(args);
        const response = {
          structuredContent: { result },
          content: [{ type: "text", text: JSON.stringify(result) }],
        };
        checkResponse?.(response, args);
        return response;
      } catch (error) {
        return {
          isError: true,
          content: [
            { type: "text", text: JSON.stringify(errorDetails(error)) },
          ],
        };
      }
    },
  );
}
tool(
  "prepare_spectra",
  "Prepare spectra",
  "Decode explicitly selected datasets into a prepared report without opening or modifying a viewer. Native formats: bruker-pdata (processed real 1D/2D), spectralworks-swx (supported centroid layout), spectralworks-swrx (supported processed-results layout). Each path names one exact dataset or file; no archive extraction or recursive discovery. One input can yield many datasets and editable suggested views. Other formats return unsupported; consider external preparation. Review every per-source outcome. Open package_path with open_report, or pass it as data_path to write_datasets in an existing report.",
  {
    sources: z
      .array(
        z.object({
          format: z
            .string()
            .min(1)
            .describe(
              "Supported: bruker-pdata, spectralworks-swx, spectralworks-swrx. Use separate entries for SWX and SWRX files. Other identifiers receive an explicit unsupported result.",
            ),
          path: z
            .string()
            .min(1)
            .describe(
              "Absolute path to one explicitly selected dataset, including its required companion files.",
            ),
          title: z
            .string()
            .min(1)
            .optional()
            .describe(
              "Optional tab title, or prefix for multiple suggested views. Suggested views remain editable.",
            ),
        }).strict(),
      )
      .min(1),
    title: z.string().min(1).optional(),
    output_dir: z
      .string()
      .optional()
      .describe(
        "Absolute parent for a new prepared-document directory; defaults to SpecDeck application data. Existing files are never overwritten.",
      ),
  },
  prepareSpectra,
  {
    idempotent: false,
    resultSchema: z.object({
      status: z.enum(["ready", "partial", "failed"]),
      package_path: z.string().nullable(),
      results: z.array(
        z.object({
          index: z.number(),
          path: z.string(),
          format: z.string(),
          status: z.enum(["loaded", "unsupported", "failed"]),
          code: z.string().optional(),
          message: z.string().optional(),
          recovery: z.string().optional(),
          setup_command: z
            .object({ command: z.string(), args: z.array(z.string()) })
            .optional(),
          dataset_id: z.string().optional(),
          view_id: z.string().optional(),
          title: z.string().optional(),
          dataset_count: z.number().int().optional(),
          view_count: z.number().int().optional(),
          summary: z.record(z.string(), z.unknown()).optional(),
          diagnostics_path: z.string().optional(),
          warnings: z.array(z.string()).optional(),
        }),
      ),
    }),
  },
);
const edit = (args, changes) =>
  library.mutate(args.report_id, {
    base_revision: args.expected_revision,
    edit: changes,
  });
const unavailableReports = z.array(z.object({report_id:z.string(),reason:z.string(),title:z.string().optional(),code:z.string().optional(),diagnostic:z.string().optional()})).optional()
  .describe("Unavailable reports; when present, results and counts cover available reports only.");
const libraryResult = z.object({
      reports: z.array(
        z.object({
          report_id: z.string(),
          id: z.string(),
          title: z.string(),
          revision: z.string(),
          created_at: z.iso.datetime().nullable(),
          updated_at: z.iso.datetime().nullable(),
          folder_id: z.string().nullable(),
          deleted_at: z.string().nullable(),
          contents: z.array(z.string()).describe("Top-level groups and report-level view titles, in authored order."),
          has_thumbnail: z.boolean(),
          counts: z.object({sources: z.number(), datasets: z.number(), observations: z.number(), molecules: z.number()}),
        }),
      ),
      total: z.number(),
      folders: z.array(z.object({id:z.string(),name:z.string(),count:z.number()})),
      trash_count: z.number(),
      statistics: z.object({reports: z.number(), sources: z.number(), datasets: z.number(), observations: z.number(), molecules: z.number()}),
      library_notice:z.object({code:z.literal('library_upgrade_required'),message:z.string()}).optional(),
      unavailable_reports: unavailableReports,
    });
tool(
  "list_reports",
  "List reports",
  "Find saved SpecDeck reports to inspect or reopen. No viewer needs to be running.",
  {
    sort: z.enum(["updated", "oldest", "title"]).optional(),
    folder: z.string().optional().describe("all (default), unfiled, trash, or a folder ID from this listing."),
    query: z.string().max(256).optional().describe("Search report titles, view titles, group names and molecule titles."),
    offset: z.number().int().nonnegative().optional(),
    limit: z.number().int().min(1).max(100).optional(),
  },
  (a) => library.list(a),
  {
    read: true,
    resultSchema: libraryResult,
  },
);
tool(
  "search_reports",
  "Search reports",
  "Find reports by words in titles, tabs/groups, molecule titles, folder names and saved source filenames/paths/titles. All whitespace-separated terms must match at word boundaries; case-insensitive, ranked by relevance. Returns short match excerpts and IDs for inspect_report, open_report or manage_library. Empty query lists filtered matches by modification time. Excludes Trash unless requested; does not open the viewer or read original files.",
  {
    query:z.string().max(256).optional(),
    folder:z.string().optional().describe("all (default), unfiled, trash, or a folder ID from list_reports."),
    updated_since:z.iso.datetime({offset:true}).optional().describe("Inclusive report modification time, not experiment acquisition time."),
    updated_until:z.iso.datetime({offset:true}).optional().describe("Inclusive report modification time."),
    datasets_min:z.number().int().nonnegative().optional(),
    datasets_max:z.number().int().nonnegative().optional().describe("Set 0 to find reports with no datasets."),
    offset:z.number().int().nonnegative().optional(),
    limit:z.number().int().min(1).max(100).optional().describe("Results per page; default 10. Follow next_offset for all matches."),
  },
  args=>library.search(args),
  {read:true,resultSchema:z.object({
    reports:z.array(z.object({
      report_id:z.string(),title:z.string(),created_at:z.iso.datetime().nullable(),updated_at:z.iso.datetime().nullable(),folder_id:z.string().nullable(),folder_name:z.string().nullable(),
      counts:z.object({sources:z.number(),datasets:z.number(),observations:z.number(),molecules:z.number()}),
      matches:z.array(z.object({field:z.enum(["title","view","group","molecule","source","folder"]),text:z.string()})),
    })),
    total:z.number(),offset:z.number(),limit:z.number(),next_offset:z.number().nullable(),unavailable_reports:unavailableReports,
  })},
);
const molecularRecordSchema=z.object({
  report_id:z.string(),report_title:z.string(),revision:z.string(),folder_id:z.string().nullable(),folder_name:z.string().nullable(),
  molecule_id:z.string(),title:z.string(),source_smiles:z.string(),canonical_structure:z.string(),formula:z.string(),score:z.number().optional(),
});
const molecularMethodSchema=z.object({version:z.number(),rdkit_version:z.string(),identity:z.string(),fingerprint:z.string(),radius:z.number(),bits:z.number(),chirality:z.boolean(),metric:z.string()});
const moleculePaging={offset:z.number().int().nonnegative().optional(),limit:z.number().int().min(1).max(100).optional().describe("Molecule matches per page; default 20, maximum 100. Follow next_offset for all matches.")};
const moleculeFolder=z.string().optional().describe("all (default), unfiled, trash, or a folder ID from list_reports. Trash is excluded unless requested.");
tool(
  "search_molecules", "Search molecules",
  "Find molecules across saved reports by exact structure or ranked Morgan/Tanimoto similarity. Query SMILES/CXSMILES or an existing report/molecule reference. Exact matching ignores atom maps and drawing labels but preserves stereo, isotopes, charge, components and tautomers. Similarity scores are not identity proofs. Returns molecule matches with report IDs; deduplicate report IDs before bulk organization. Read-only apart from rebuildable caches; requires the prepared scientific runtime for uncached structures. Does not open the viewer.",
  {query:z.union([z.object({smiles:z.string().trim().min(1).max(100000)}).strict(),z.object({report_id:session.report_id,molecule_id:id}).strict()]),
   mode:z.enum(["exact","similarity"]),min_similarity:z.number().min(0).max(1).optional().describe("Similarity mode only. Omit for nearest matches without a score cutoff."),folder:moleculeFolder,...moleculePaging},
  args=>library.searchMolecules(args),
  {read:true,resultSchema:z.object({records:z.array(molecularRecordSchema),total:z.number(),total_reports:z.number(),offset:z.number(),limit:z.number(),next_offset:z.number().nullable(),mode:z.enum(["exact","similarity"]),query_structure:z.string(),method:molecularMethodSchema,unavailable_reports:unavailableReports})},
);
tool(
  "list_molecules", "List molecules",
  "Read compact structures and report/molecule IDs for custom chemical searches or analysis. Supply report_id OR folder; otherwise lists active reports. No spectra, atom tables or drawings. For complete scoped data set export_path to a NEW absolute JSON file and omit pagination; returns only path, count and method. Never overwrites a file. Rebuildable indexing may require the prepared scientific runtime. Does not open the viewer.",
  {report_id:session.report_id.optional(),folder:moleculeFolder,...moleculePaging,export_path:z.string().optional()},
  args=>library.listMolecules(args),
  {resultSchema:z.union([
    z.object({records:z.array(molecularRecordSchema),total:z.number(),offset:z.number(),limit:z.number(),next_offset:z.number().nullable(),method:molecularMethodSchema,unavailable_reports:unavailableReports}),
    z.object({export_path:z.string(),total:z.number(),method:molecularMethodSchema,unavailable_reports:unavailableReports}),
  ])},
);
tool(
  "open_report",
  "SpecDeck",
  "Display a report in the native SpecDeck panel. Use report_id to reopen saved work. Import with package_path or inline report; reuse is keyed by file path or inline document ID. A different path can create another report. Reopening uses saved content; use replace_report to apply edits. Returns a durable report_id for later tools; no browser URL is needed. In hosts without MCP Apps the report remains available through tools.",
  { ...input, report_id: session.report_id.optional() },
  async (a) => {
    if (a.report_id) {
      requireValue(
        !a.package_path && !a.report && !a.base_dir,
        "Supply report_id OR new report input",
      );
      const state = await library.access(a.report_id, (s) =>
        ({...library.reference(a.report_id, s), warnings: depictionWarnings(s.pkg)}),
      );
      return { ...state, reused: true };
    }
    return library.open(a);
  },
  {
    meta: renderMetadata,
    resultSchema: z.object({
      report_id: z.string(),
      id: z.string(),
      title: z.string(),
      revision: z.string(),
      created_at:z.iso.datetime().nullable(),
      updated_at:z.iso.datetime().nullable(),
      reused: z.boolean(),
      warnings: z.array(z.string()),
    }),
  },
);
tool('export_report','Export portable report',
  'Create a self-contained portable report package in a new absolute output_dir. Includes retained numerical and image data; never overwrites an existing directory.',
  {...session,output_dir:z.string(),expected_revision:z.string().optional()},
  a=>library.export(a.report_id,a.output_dir,a.expected_revision),
  {resultSchema:z.object({report_id:z.string(),revision:z.string(),package_path:z.string()})});
tool('export_html','Export interactive HTML',
  'Export saved SpecDeck reports as interactive HTML viewing copies when explicitly requested by the user. Create one self-contained HTML file or a collection with a library page, preserving the supplied report order. Requires a new absolute output path; existing files and original reports are unchanged. Use export_report for portable data packages.',
  {
    reports:z.array(z.object({
      report_id:session.report_id.describe('ID of the saved report to export.'),
      expected_revision:z.string().min(1).optional().describe('Export only if the saved report still has this revision.'),
      view_id:id.optional().describe('View to show when this exported report opens. Otherwise use the report’s default view.'),
    }).strict()).min(1).describe('Reports to export, in collection order. Each entry requires a saved report_id.'),
    mode:z.enum(['report','collection']).describe('Use report for one self-contained HTML file; requires exactly one report. Use collection for a directory containing SpecDeck-library.html and linked report files.'),
    output:z.string().min(1).describe('New absolute .html file path for report mode, or new absolute directory path for collection mode.'),
    title:z.string().trim().min(1).optional().describe('Collection title. Defaults to Report collection. Only valid in collection mode.'),
    quality:z.enum(['compact','lossless']).default('compact').describe('Defaults to compact. Both modes use compression. Compact reduces intensity precision and suppresses 2D values below 0.1% of each grid’s maximum magnitude. Lossless preserves numerical values.'),
  },
  async ({reports,mode,output,title,quality})=>{
    requireValue(mode!=='report'||reports.length===1,'Report mode requires exactly one report');
    requireValue(mode==='collection'||title===undefined,'title is only valid in collection mode');
    if(mode==='report'){
      const result=await exportHTML({...reports[0],output,quality,library:library.root});
      return {path:result.path,entry_path:result.path,bytes:result.bytes,quality:result.quality,
        reports:[{report_id:reports[0].report_id,path:result.path,revision:result.revision,bytes:result.bytes,warnings:result.warnings}]};
    }
    const result=await exportHTMLCollection({manifest:{reports,...(title===undefined?{}:{title})},output,quality,library:library.root});
    return {path:result.path,entry_path:result.index,bytes:result.bytes,quality:result.quality,
      reports:result.reports.map((entry,i)=>({report_id:reports[i].report_id,path:path.join(result.path,entry.file),revision:entry.revision,bytes:entry.bytes,warnings:entry.warnings}))};
  },
  {idempotent:false,resultSchema:z.object({
    path:z.string(),entry_path:z.string(),bytes:z.number().int().nonnegative(),quality:z.enum(['compact','lossless']),
    reports:z.array(z.object({report_id:z.string(),path:z.string(),revision:z.string(),bytes:z.number().int().nonnegative(),warnings:z.array(z.string())})),
  })});
tool(
  "get_view_link",
  "Link to report view",
  "Return a validated link to a saved report view. Uses a native app link when available; otherwise starts or reuses a local browser viewer reading the shared library. Optional annotation_id highlights an observation; bounds set the visible axis ranges in displayed units. Links open the current report, not a frozen revision.",
  {
    ...session,
    view_id: id,
    annotation_id: id.optional(),
    bounds: z.object({
      x: z.array(z.number()).length(2).optional(),
      y: z.array(z.number()).length(2).optional(),
    }).strict().optional(),
  },
  createViewLinker(library),
  {
    read: false,
    resultSchema: z.object({
      url: z.string(), report_id: z.string(), view_id: z.string(), revision: z.string(),
    }),
  },
);
tool(
  "validate_report",
  "Validate report",
  "Check arrays, axes, references and SMILES without opening a viewer. Returns validity, report identity, revision, record counts and drawing warnings; no report records or arrays. Molecule depiction requires the prepared scientific runtime; missing runtime returns an external setup command.",
  input,
  async (a) => library.storageTransaction(async()=>validationReceipt(await readReportInput(a, {store:library.store}))),
  {
    read: true,
    resultSchema: z.object({
      valid: z.literal(true),
      id: z.string(),
      title: z.string(),
      revision: z.string(),
      counts,
      warnings: z.array(z.string()),
    }),
  },
);
tool(
  "inspect_report",
  "Inspect report contents",
  "Inspect a saved report’s overview or records by section. For observations, select section annotations and narrow results using query, dataset_id, view_id, entity_ids or molecule_id as appropriate. For views displaying a dataset, use section views with dataset_id. Results include report identity, revision, counts and paginated records. Filters intersect before pagination and field selection, preserving report order. Use fields to select returned record fields and expected_revision for consistent reads. Spectral observation_count and integral_count cover whole datasets, not peak counts or completeness scores. Dataset sample arrays, asset data and molecular graph, depiction, geometry, SVG and atom tables are excluded. Use inspect_molecule for full molecular inspection. Inspection records may omit fields; do not use them as complete replacement payloads. Use inspect_table for table values. Use inspect_dataset for retained numerical values.",
  {
    ...session,
    section: z
      .enum(inspectionSections)
      .optional()
      .describe(
        "Default overview returns short tab records; report returns report-level id, title and optional summary, explanation, context and details; other sections return their metadata. Views use title for tab names, series for spectral dataset references, and asset_id for images.",
      ),
    fields: z.array(z.string().regex(/^[A-Za-z_][A-Za-z0-9_-]{0,127}$/)).min(1).max(32)
      .refine(values => new Set(values).size === values.length, "fields must be distinct").optional()
      .describe("Return selected top-level record fields; id is always included. Example: [title, summary, explanation]. Absent fields are omitted; unavailable_fields lists names absent from every returned record. No nested paths or access to excluded payloads."),
    include_curve_points: z.boolean().optional()
      .describe("Include stored integral curve coordinates. Annotations only; default false."),
    dataset_id: id.optional().describe("Existing dataset ID. For annotations: observations anchored to it, including integrals. For views: tabs with any series referencing it, including overlays."),
    view_id: id.optional().describe("For section annotations only: observations anchored to a spectrum or image view's data. Overlays include all series; zoom and visibility do not restrict matches. Molecule/scheme views are unsupported."),
    query: z.string().refine(value => value.trim().length > 0, "query must be nonblank").optional()
      .describe("For section annotations only: case-insensitive search of title, summary, explanation, context and nested details keys and values. Every whitespace-separated term must occur as a literal substring in at least one of those fields. No regex, fuzzy matching or ranking. Searches full text regardless of selected output fields."),
    molecule_id: id.optional().describe("For section annotations only: return annotations linked to this report-local molecule through direct targets or entity assignments, including ambiguous candidates."),
    entity_ids: z.array(id).min(1).max(100).optional().describe("For section annotations only: observations linked to any of these existing entities, including unassigned ones; paginated with offset/limit."),
    ids: z
      .array(id)
      .min(1)
      .max(100)
      .optional()
      .describe(
        "Filter the selected section by IDs; integrals use annotation IDs, overview uses view IDs.",
      ),
    offset: z.number().int().nonnegative().optional(),
    limit: z
      .number()
      .int()
      .min(1)
      .max(100)
      .optional()
      .describe("Records per page, default 20, maximum 100."),
    expected_revision: z
      .string()
      .optional()
      .describe(
        "Optional revision guard, useful when paging or reading related records.",
      ),
  },
  ({ report_id, ...query }) => library.inspect(report_id, query),
  { read: true, resultSchema: inspectionResult },
);
const datasetInterval = z.array(z.number()).length(2).refine(([low,high])=>low<=high,'Bounds must be increasing.');
const datasetBounds = z.strictObject({x:datasetInterval.optional(),y:datasetInterval.optional()});
const retainedArray = z.object({blob:z.string(),dtype:z.enum(['float32-le','float64-le']),length:z.number().int().positive(),nulls:z.string().optional()});
const datasetInspection = {
  report_id:z.string(),revision:z.string(),dataset_id:id,kind:z.enum(['trace','grid']),
  axes:z.record(z.string(),z.unknown()),source_ids:z.array(id),
  selection:z.object({bounds:datasetBounds,original_shape:z.array(z.number().int().positive()),returned_shape:z.array(z.number().int().positive()),complete:z.boolean()}),
  source_arrays:z.object({x:retainedArray,y:retainedArray,z:retainedArray.optional()}),
};
tool('inspect_dataset','Inspect dataset values',
 'Read retained numerical values from a saved trace or grid. Returns exact samples in stored order, with units and revision; no processing or downsampling. Small selections return inline. Set output_dir for binary files and a metadata manifest in a new directory. Use inspect_table for tables. Does not modify the report.',
 {...session,dataset_id:id,
   expected_revision:z.string().optional().describe('Reject if the report has changed since this revision.'),
   bounds:datasetBounds.optional().describe('Inclusive bounds in stored dataset units. Trace: x only. Grid: x and/or y. Omit for all samples; preserves original coordinate order.'),
   output_dir:z.string().min(1).optional().describe('New absolute scratch directory; never overwritten. Writes binary arrays, masks and dataset.json. Omit for inline values, limited to 2,000 samples/cells and a 128 KiB response.'),
 },
 ({report_id,...query})=>library.dataset(report_id,query),
 {read:false,idempotent:false,checkResponse:(response,args)=>{
   if(args.output_dir===undefined && Buffer.byteLength(JSON.stringify(response),'utf8')>INLINE_BYTES)
     throw Object.assign(new Error('Dataset selection exceeds the inline response limit.'),{
       code:'dataset_too_large',
       recovery:'Set output_dir to a new absolute directory for numerical files, or request narrower bounds.',
     });
 },resultSchema:z.union([
   z.object({...datasetInspection,data:z.object({x:z.array(z.number()),y:z.array(z.number().nullable()),z:z.array(z.number()).optional()})}),
   z.object({...datasetInspection,output_dir:z.string(),manifest_path:z.string()}),
 ])});
tool('inspect_table','Inspect table values',
 'Read table values by dataset ID, optionally selecting exact row/column areas. Returns typed columns and paginated rows, without opening a viewer. Areas form a union; unselected cells are omitted. Use expected_revision from selection context for consistent reads.',
 {...session,...tableQuery.shape}, ({report_id,...query})=>library.table(report_id,query),
 {read:true,resultSchema:z.object({id:z.string(),dataset_id:z.string(),revision:z.string(),columns:z.array(z.object({id:z.string(),label:z.string(),type:z.enum(['number','text','boolean']),unit:z.string().nullable().optional()})),rows:z.array(z.object({id:z.string(),values:z.record(z.string(),z.union([z.number(),z.string(),z.boolean(),z.null()]))})),total:z.number().int(),offset:z.number().int(),limit:z.number().int(),next_offset:z.number().int().nullable()})});
server.registerTool("inspect_molecule", {
  title: "Inspect molecule",
  description: "Retrieve the stored explicit-atom graph with stable atom IDs, groups, stereochemistry and optional depiction/geometry. For computation set export_path to a new absolute JSON file containing {revision, molecule}. Molecular fields are nested under molecule; the response stays compact. Atom IDs are scoped to this molecule and are not SMILES indices. Structural input is SMILES/CXSMILES, not an authored graph. Set preview:true to receive a PNG of the molecule’s current saved 2D depiction.",
  inputSchema: strictToolInput(z.object({
    ...session,
    molecule_id: id,
    export_path: z.string().optional(),
    expected_revision: z.string().optional(),
    preview: z.boolean().default(false).describe('Include a PNG of the molecule’s current saved 2D depiction. Default false.'),
  })),
  // Optional export creates a local file, though the report stays unchanged.
  annotations: {readOnlyHint:false, destructiveHint:false, idempotentHint:false, openWorldHint:false},
  outputSchema: z.object({result: z.object({
      revision: z.string(),
      molecule: moleculeResult.optional(),
      export_path: z.string().optional(),
      molecule_id: id.optional(),
      atom_count: z.number().optional(),
      fingerprint: z.string().optional(),
  })}),
}, async args => {
  try {
    const {previewPNG, ...result} = await library.molecule(args.report_id, args.molecule_id, args);
    return {
      structuredContent: {result},
      content: [{type:'text',text:JSON.stringify(result)}, ...(previewPNG ? [{type:'image',mimeType:'image/png',data:previewPNG.toString('base64')}] : [])],
    };
  } catch (error) {
    return {isError:true,content:[{type:'text',text:JSON.stringify(errorDetails(error))}]};
  }
});
tool(
  "replace_report",
  "Replace complete report",
  "Replace the complete report atomically from package_path OR inline report; omitted records are removed. Preserve document ID and retained molecules’ exact SMILES and saved graph/hydrogen_reference. Prefer targeted edits.",
  { ...input, ...mutation },
  async (a) => library.replace(a.report_id,a,a.expected_revision),
  { destructive: true, resultSchema: mutationResult },
);
tool(
  "update_records",
  "Update report records",
  "Update fields on existing report records without replacing other fields. For spectrum/image views, set observation_ids to the IDs to display ([]: none), or unset it for all. Each set value replaces one complete top-level field; unset removes a field. Objects and arrays are not merged. Supply updates or data_path. Requires the current report revision; the batch is validated together.",
  {...mutation, data_path:dataPath, updates:recordUpdates.shape.updates.optional()},
  async a => edit(a, await readUpdate(a, recordUpdates)),
  {destructive:true, resultSchema:mutationResult},
);
tool(
  "write_molecules",
  "Write molecules",
  "Create or replace complete authored molecule records from SMILES/CXSMILES; atom IDs and the expanded graph are persisted. Use update_records to change individual fields while preserving the rest. Changed structure requires a new molecule ID. Never submit graph or atom tables as structural input. Optional views are upserted in the same transaction. Supply inline molecules and optional views OR data_path containing those fields. Set export_path to write {revision, molecules}, with submitted molecules’ stored records keyed by molecule ID, including atom IDs for linking or computation.",
  {
    ...mutation,
    data_path: dataPath,
    molecules: moleculePayload.shape.molecules.optional(),
    views: z.array(view).optional(),
    export_path: z.string().optional().describe('Absolute path to a new JSON file. Existing files are never overwritten.'),
  },
  async (a) => library.mutate(a.report_id, {
    base_revision:a.expected_revision, edit:await readUpdate(a, moleculePayload),
  }, true, {export_path:a.export_path}),
  { destructive: true, resultSchema: mutationResult.extend({export_path:z.string().optional()}) },
);
tool(
  "write_views",
  "Write views",
  "Upsert full view records by ID, preserving other tabs. Agent chooses titles, group_path navigation and presentation. Schemes use items, groups and connections with flow, cycle or manual layout; native 2D/3D molecules retain atom selection. Image views display standalone retained images, including rendered PDF pages, with point or region annotations. Optional assets import static SVG/PNG/WebP files into the report in the same transaction. Inline asset file paths must be absolute; data_path file references resolve beside that JSON. Optional view_order reorders all resulting tabs by ID without resending records. Without it, existing positions stay fixed and new views append. Supply views and/or view_order, optionally with assets, OR data_path containing those fields. Table views reference a table dataset_id.",
  { ...mutation, data_path: dataPath, ...viewPayload.shape },
  async (a) => {
    const payload = await readUpdate(a, viewPayload);
    if (payload.assets && !a.data_path) requireValue(payload.assets.every(asset => path.isAbsolute(asset.file)), 'Inline asset paths must be absolute');
    if (payload.assets) payload.assets = await resolveAssets(payload.assets, a.data_path ? path.dirname(a.data_path) : process.cwd());
    return edit(a, payload);
  },
  { destructive: true, resultSchema: mutationResult },
);
server.registerTool('render_view', {
  title:'Preview scheme',
  description:'Render a saved scheme as a self-contained SVG resource with its revision, dimensions and layout warnings. Does not alter the report or open a browser. 3D items use their authored initial orientation; atom interaction remains available in the viewer. Currently supports scheme views only. Set diagnostics_only to true to return revision, dimensions and layout warnings without the SVG resource.',
  inputSchema:strictToolInput(z.object({report_id:session.report_id,view_id:id,expected_revision:z.string().optional(),diagnostics_only:z.boolean().default(false)})),
  annotations:{readOnlyHint:true,destructiveHint:false,idempotentHint:true,openWorldHint:false},
  outputSchema:z.object({report_id:z.string(),view_id:z.string(),revision:z.string(),width:z.number(),height:z.number(),warnings:z.array(z.string())}),
}, async args => {
  try {
    return await library.access(args.report_id,({pkg})=>{
      requireValue(args.expected_revision===undefined||args.expected_revision===pkg.revision,'Revision conflict; inspect the report again');
      const view=pkg.views.find(v=>v.id===args.view_id);
      requireValue(view, 'render_view: unknown view ID ' + quotedID(args.view_id));
      requireValue(view.kind==='scheme', 'render_view supports scheme views only; view ' + quotedID(args.view_id) + ' has kind ' + quotedID(view.kind));
      const {svg,...result}=renderSchemeSVG(view,Object.fromEntries(pkg.molecules),pkg.assets);
      const metadata={report_id:args.report_id,view_id:args.view_id,revision:pkg.revision,...result,
        warnings:[...result.warnings,...depictionWarnings(pkg,[view])]};
      const content=[{type:'text',text:JSON.stringify(metadata)}];
      if(!args.diagnostics_only)content.push({type:'resource',resource:{uri:`specdeck://reports/${args.report_id}/schemes/${args.view_id}/${pkg.revision}.svg`,mimeType:'image/svg+xml',text:svg}});
      return {structuredContent:metadata,content};
    });
  } catch(error) {return {isError:true,content:[{type:'text',text:JSON.stringify(errorDetails(error))}]};}
});
tool(
  "write_annotations",
  "Add or update observations",
  "Upsert full annotation records by ID. Supply a spectral, image or table anchor, title, compact summary and optional explanation, context, details, atom targets or integral metadata. Retain existing metadata and links when replacing a record. The agent chooses scientific methods; this tool checks representation. Supply annotations OR data_path containing an annotations array; prefer the file for large generated batches.",
  {
    ...mutation,
    data_path: dataPath,
    annotations: z.array(annotation).min(1).optional(),
  },
  async (a) => edit(a, await readUpdate(a, annotationPayload)),
  { destructive: true, resultSchema: mutationResult },
);
tool(
  "write_entities",
  "Update evidence links",
  "Create or replace full shared-identity records when observations refer to the same underlying thing, including NMR resonances and tracked ions. Kinds are open text; entities can remain unassigned. Link with entities:[{entity_id,axis?}]. Include annotations and paired alternatives atomically; each alternative maps entities to non-overlapping atoms or atom groups, with all atoms in each group assigned together. Exact assigns one atom or one whole molecule; collective means all selected atoms contribute; ambiguous means one unresolved candidate atom. No scientific inference runs here.",
  {
    ...mutation,
    data_path: dataPath,
    ...Object.fromEntries(
      Object.entries(evidencePayload.shape).map(([k, v]) => [k, v.optional()]),
    ),
  },
  async (a) => {
    const payload = await readUpdate(a, evidencePayload);
    requireValue(Object.keys(payload).length > 0, "Supply entity evidence");
    return edit(a, payload);
  },
  { destructive: true, resultSchema: mutationResult },
);
tool(
  "write_datasets",
  "Write datasets",
  "Upsert full prepared dataset, source and optional view records together. Supply data_path (JSON fragment with datasets, sources and views) OR datasets. File descriptors resolve beside data_path, or beneath base_dir for inline inputs. No vendor decoder or scientific processing runs here. Table datasets use typed columns and stable row IDs; null means missing.",
  {
    ...mutation,
    data_path: z.string().optional().describe(dataPath.description),
    ...datasetPayload.partial().shape,
    base_dir: z.string().optional(),
  },
  async (a) => {
    requireValue(
      Boolean(a.data_path) !== Boolean(a.datasets),
      "Supply data_path OR datasets",
    );
    if (a.data_path)
      requireValue(a.base_dir === undefined, "Put sources and views inside the data_path fragment; base_dir applies only to inline inputs");
    const data = await readUpdate(a, datasetPayload, {preparedReport: true});
    requireValue(!a.base_dir || path.isAbsolute(a.base_dir), "base_dir must be absolute");
    const base = a.data_path ? path.dirname(await fs.realpath(a.data_path)) : a.base_dir ?? process.cwd();
    const changes = {
      datasets: data.datasets,
    };
    for (const key of ["sources", "views"])
      if (data[key] !== undefined) changes[key] = data[key];
    return library.mutate(a.report_id,{base_revision:a.expected_revision,edit:changes},true,{base});
  },
  { destructive: true, resultSchema: mutationResult },
);
tool(
  "remove_records",
  "Remove report records",
  "Remove explicitly identified records in one transaction. Rejects dangling references. Use replace_report when replacing dependent records together.",
  {
    ...mutation,
    remove: z.strictObject({
      assets: z.array(id).optional(),
      sources: z.array(id).optional(),
      datasets: z.array(id).optional(),
      molecules: z.array(id).optional(),
      views: z.array(id).optional(),
      annotations: z.array(id).optional(),
      entities: z.array(id).optional(),
      assignment_alternatives: z.array(id).optional(),
    }),
  },
  (a) => edit(a, { remove: a.remove }),
  { destructive: true, resultSchema: mutationResult },
);
registerNativeUI(server, mutationResult, libraryResult);
for (const [name, title] of Object.entries({
  contract: "Array and view contract",
  observations: "Observation fields, anchors and markers",
  preparation: "Native preparation and external fallback",
  lcms: "LC–MS analysis and presentation",
  molecules: "SMILES/CXSMILES, groups and 3D",
  schemes: "Reaction scheme composition and artwork",
  evidence: "Entities and molecular assignments",
  integrals: "Integral overlay methods",
  "science-runtime": "External scientific runtime",
  "html-export": "Interactive HTML exports and collections",
})) {
  server.registerResource(
    name,
    "specdeck://docs/" + name,
    { title, mimeType: "text/markdown" },
    async (uri) => ({
      contents: [
        {
          uri: uri.href,
          mimeType: "text/markdown",
          text: await fs.readFile(
            new URL(
              name === "lcms"
                ? "../skills/experimental-analysis/references/lcms.md"
                : "../skills/specdeck/references/" + name + ".md",
              import.meta.url,
            ),
            "utf8",
          ),
        },
      ],
    }),
  );
}
await server.connect(new StdioServerTransport());
