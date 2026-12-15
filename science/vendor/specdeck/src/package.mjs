import {recordIDsError} from './id-diagnostics.mjs';
import {readRegularFile} from './file-input.mjs';
import {isBlobRef} from './blob-store.mjs';
import {readArrayFile} from './array-files.mjs';
import {validateReportDates} from './report-dates.mjs';
import {checkReportMetadata} from './report-compatibility.mjs';
import {tableDataset, tableAnchor, viewContent, annotationContent, reportStructure} from './report-schema-bundle.mjs';
import {validateTableLocation} from '../web/table-model.mjs';
import {assertRecordDetails} from './details-value.mjs';
import {resolveAssets,assetMetadata} from './assets.mjs';
import { validateViewRange } from '../web/view-ranges.mjs';
import { validateSeriesDisplay } from '../web/series-display.mjs';
import { validatePlotStyle } from "../web/plot-style.mjs";
import { validGroupPath, observationSelectionError } from "../web/view-group-model.mjs";
import { validateEvidence, projectedAnnotations } from "./evidence.mjs";
import { storedMolecule } from "./molecules.mjs";
import fs from "node:fs/promises";
import path from "node:path";
import crypto from "node:crypto";
import { measureIntegrals } from "../web/integration.mjs";
import {
  loadMolecules,
  resolveMolecularDepictions,
  isMolecularView,
  moleculeIDs,
  validateMolecularView,
  validateTargets,
} from "./molecules.mjs";
import { resolveView } from "./presentation.mjs";

export const hash = (value) =>
  crypto.createHash("sha256").update(value).digest("hex");
export function requireValue(ok, message) {
  if (!ok) throw new Error(message);
}
const idOK = (id) => typeof id === "string" && /^(?!\.{1,2}$)[\w.-]+$/.test(id);
function unique(items, label) {
  requireValue(Array.isArray(items), `${label} must be an array`);
  const ids = items.map(item => item?.id);
  const error = recordIDsError(ids, label);
  requireValue(!error, error);
  return new Set(ids);
}
export function extent(values) {
  let lo = Infinity,
    hi = -Infinity;
  for (const v of values)
    if (v !== null) {
      lo = Math.min(lo, v);
      hi = Math.max(hi, v);
    }
  requireValue(Number.isFinite(lo), "Array contains no finite values");
  return [lo, hi];
}
async function readArray(value, base, field) {
  if (Array.isArray(value)) return value;
  const {bytes,dtype,mask}=await readArrayFile(value,base,field),width=dtype==='float64-le'?8:4;
  const result=new Array(value.length);
  for(let i=0;i<result.length;i++){
    const sample=width===8?bytes.readDoubleLE(i*width):bytes.readFloatLE(i*width);
    // Missing samples still carry finite source bytes; a mask cannot conceal NaN.
    requireValue(Number.isFinite(sample),field+': expected finite numbers');
    result[i]=mask&&(mask[i>>3]&(1<<(i&7)))?null:sample;
  }
  return result;
}

function numbers(a, field, gaps = false) {
  requireValue(
    a.length > 0 &&
      a.every(
        (v) =>
          (gaps && v === null) || (typeof v === "number" && Number.isFinite(v)),
      ),
    `${field}: expected finite numbers${gaps ? " or null gaps" : ""}`,
  );
}
function monotonic(a) {
  const sign = Math.sign(a[1] - a[0]);
  return sign && a.every((v, i) => i === 0 || Math.sign(v - a[i - 1]) === sign);
}
// Allow only floating-point roundoff at an endpoint, not a data-resolution tolerance.
// Scale each endpoint independently so a large opposite bound cannot widen the check.
function withinBoundaryRoundoff(value, bound) {
  return Math.abs(value - bound) <=
    4 * Number.EPSILON * Math.max(Math.abs(value), Math.abs(bound));
}
export function validateAnchor(anchor, datasets, assets = [], context = "Anchor") {
  const need = (ok, message) => requireValue(ok, context + ": " + message);
  if(anchor?.kind === 'table'){tableAnchor.parse(anchor);validateTableLocation(anchor,datasets.get(anchor.dataset_id));return;}
  const image = anchor?.asset_id !== undefined;
  need(image ? anchor.dataset_id === undefined : anchor?.dataset_id !== undefined,
    'Anchor must reference exactly one dataset_id or asset_id');
  const d = image ? assets.find(a => a.id === anchor.asset_id) : datasets.get(anchor?.dataset_id);
  need(d, `unknown ${image ? "asset_id" : "dataset_id"} ${JSON.stringify(image ? anchor.asset_id : anchor?.dataset_id)}`);
  need(
    ["point", "region"].includes(anchor.kind),
    "Anchor kind must be point or region",
  );
  const c = anchor.coordinates;
  need(
    c && Object.keys(c).every((k) => ["x", "y"].includes(k)),
    "Anchor coordinates must use x and optional y",
  );
  for (const axis of [
    "x",
    ...(image || d.kind === "grid" || c.y !== undefined ? ["y"] : []),
  ]) {
    const v = c[axis];
    need(
      Array.isArray(v) &&
        v.length === (anchor.kind === "point" ? 1 : 2) &&
        v.every(Number.isFinite),
      `Anchor ${axis} needs ${anchor.kind === "point" ? "one coordinate" : "two bounds"}`,
    );
    const [lo, hi] = image ? [0, 1] : d.bounds[axis];
    need(
      v.every((n) =>
        (n >= lo || !image && withinBoundaryRoundoff(n, lo)) &&
        (n <= hi || !image && withinBoundaryRoundoff(n, hi)),
      ),
      `coordinates.${axis} ${JSON.stringify(v)} lies outside ${image ? "image [0,1]" : "dataset"} bounds [${lo},${hi}] for ${JSON.stringify(image ? anchor.asset_id : anchor.dataset_id)}`,
    );
    if (image && anchor.kind === 'region') need(v[0] !== v[1], 'Image region must have nonzero width and height');
  }
}
function datasetFingerprint(record,doc,data,stored){
  if(record.kind==='table')return hash(JSON.stringify({record,sources:(doc.sources??[]).filter(s=>record.source_ids.includes(s.id))}));
  const keys=record.kind==='grid'?['x','y','z']:['x','y'];
  const identity=crypto.createHash('sha256').update(JSON.stringify({kind:record.kind,axes:record.axes,sources:(doc.sources??[]).filter(s=>record.source_ids.includes(s.id)),processing:record.details?.processing??null}));
  for(const key of keys){identity.update(key);if(stored)identity.update(JSON.stringify(data[key]));else{const values=data[key],bytes=Buffer.allocUnsafe(65536);let offset=0;for(const value of values){bytes.writeDoubleLE(value===null?NaN:value,offset);offset+=8;if(offset===bytes.length){identity.update(bytes);offset=0;}}if(offset)identity.update(bytes.subarray(0,offset));}}
  return identity.digest('hex');
}

async function loadDataset(record, sources, doc, base, store, cache, decodedBudget) {
  if(record.kind === 'table') {
    tableDataset.parse(record);
    requireValue(record.source_ids.every(id=>sources.has(id)),record.id+': unknown source_id');
    return {...record,fingerprint:datasetFingerprint(record,doc,record.data,true)};
  }
  requireValue(
    ["trace", "grid"].includes(record.kind),
    `${record.id}: kind must be trace or grid`,
  );
  requireValue(
    Array.isArray(record.source_ids) &&
      record.source_ids.every((id) => sources.has(id)),
    `${record.id}: source_ids must reference sources (empty is allowed for synthetic data)`,
  );
  requireValue(
    record.kind !== "trace" || !Object.hasOwn(record.data ?? {}, "z"),
    `${record.id}: trace data.z is not supported; traces use only data.x and data.y`,
  );
  const keys = record.kind === "grid" ? ["x", "y", "z"] : ["x", "y"];
  const arrays = {}, refs = {}, stats = {};
  // Computed integrals already require decoded arrays. Reuse decoding during
  // ingestion only when the whole dataset fits the existing cache budget.
  const decodedBytes=keys.reduce((n,k)=>n+(Number.isSafeInteger(record.data?.[k]?.length)?record.data[k].length*8:Infinity),0);
  const retainDecoded=!!(store&&decodedBudget?.ids.has(record.id)&&decodedBytes<=decodedBudget.remaining);
  if(retainDecoded)decodedBudget.remaining-=decodedBytes;
  for (const key of keys) {
    requireValue(typeof record.axes?.[key]?.label === 'string' && (typeof record.axes[key].unit === 'string' || record.axes[key].unit === null), record.id + ': axis needs label and unit');
    requireValue(record.axes[key].quantity === undefined || typeof record.axes[key].quantity === 'string' && record.axes[key].quantity.trim(), record.id + ': invalid axis quantity');
    const gaps=record.kind==='trace'&&key==='y';
    if(store){
      const value=record.data?.[key],ref=isBlobRef(value)?{...value}:await store.putArray(value,base,record.id+'.'+key,{gaps,cache,retainDecoded});
      refs[key]=ref;stats[key]=await store.describeArray(ref);requireValue(gaps||!stats[key].hasNulls,record.id+': null gaps only allowed in trace y');
      Object.defineProperty(arrays,key,{enumerable:true,get:()=>store.readArray(ref)});
    }else{
      requireValue(!isBlobRef(record.data?.[key]),'Stored data references require their report library');
      const values=await readArray(record.data?.[key],base,record.id+'.'+key);numbers(values,record.id+'.'+key,gaps);arrays[key]=values;
      stats[key]={length:values.length,bounds:extent(values),monotonic:values.length>1&&monotonic(values)};
    }
  }
  if(record.kind==='trace')requireValue(stats.x.length===stats.y.length,record.id+': x/y lengths differ');
  else {
    requireValue(stats.x.length>1&&stats.y.length>1&&stats.x.monotonic&&stats.y.monotonic,record.id+': grid axes must be strictly monotonic with at least two points');
    requireValue(stats.z.length===stats.x.length*stats.y.length,record.id+': z must be row-major [y,x]');
  }
  const bounds=Object.fromEntries(keys.map(k=>[k,stats[k].bounds]));
  // Hash bounded binary chunks, never one giant numerical JSON string.
  const fingerprint=datasetFingerprint(record,doc,store?refs:arrays,Boolean(store));
  return {...record,data:arrays,bounds,fingerprint,lengths:Object.fromEntries(keys.map(k=>[k,stats[k].length])),...(store?{data_ref:refs}:{})};
}

function validateView(v, datasets) {
  if(v.kind === 'table') {
    requireValue(datasets.get(v.dataset_id)?.kind === 'table',v.id+': table view requires a table dataset');
    requireValue(Object.keys(v).every(k=>['id','kind','title','dataset_id','context','details','summary','explanation','group_path','observation_ids','molecule_ids'].includes(k)),v.id+': unknown table view field');
    return;
  }
  requireValue(
    typeof v.title === "string" && v.title.trim(),
    `${v.id}: a tab title is required`,
  );
  requireValue(
    ["line", "sticks", "contour", "heatmap"].includes(v.kind),
    `${v.id}: unknown view kind`,
  );
  requireValue(
    Array.isArray(v.series) && v.series.length > 0,
    `${v.id}: series required`,
  );
  for (const [index, s] of v.series.entries()) {
    requireValue(
      s && typeof s === "object",
      `${v.id}: series entries must be objects`,
    );
    const d = datasets.get(s.dataset_id);
    const context = `View ${v.id}, series[${index}]`;
    requireValue(d, `${context}: unknown dataset_id ${JSON.stringify(s.dataset_id)}`);
    const kind = ["contour", "heatmap"].includes(v.kind) ? "grid" : "trace";
    requireValue(
      d.kind === kind,
      `${context}: ${v.kind} requires ${kind} data; ${JSON.stringify(s.dataset_id)} is a ${d.kind}`,
    );
  }
  requireValue(
    !["contour", "heatmap"].includes(v.kind) || v.series.length === 1,
    `${v.id}: grid views currently take one dataset`,
  );
  requireValue(
    v.navigation === undefined || ["x", "xy"].includes(v.navigation),
    `${v.id}: navigation must be x or xy`,
  );
  requireValue(
    v.contour_levels === undefined ||
      (v.kind === "contour" &&
        Array.isArray(v.contour_levels) &&
        v.contour_levels.length > 0 &&
        v.contour_levels.every(Number.isFinite)),
    `${v.id}: contour_levels requires a nonempty finite array on a contour view`,
  );
  validatePlotStyle(v);
  validateSeriesDisplay(v, datasets);
  for (const a of ["x", "y"]) {
    requireValue(
      v[a] === undefined ||
        (v[a] && typeof v[a] === "object" && !Array.isArray(v[a])),
      `${v.id}: ${a} settings must be an object`,
    );
    requireValue(
      v[a]?.include_zero === undefined ||
        typeof v[a].include_zero === "boolean",
      `${v.id}: ${a}.include_zero must be boolean`,
    );
    requireValue(
      !(v[a]?.include_zero && v[a]?.scale === "log"),
      `${v.id}: log ${a} cannot include zero`,
    );
    requireValue(
      v[a]?.direction === undefined ||
        ["ascending", "descending"].includes(v[a].direction),
      `${v.id}: ${a}.direction must be ascending or descending`,
    );
    requireValue(
      v[a]?.scale === undefined || ["linear", "log"].includes(v[a].scale),
      `${v.id}: ${a}.scale must be linear or log`,
    );
    if (v[a]?.range !== undefined) validateViewRange(v[a].range, a, v, [...datasets.values()]);
    const first = datasets.get(v.series[0].dataset_id);
    for (const s of v.series) {
      const d = datasets.get(s.dataset_id);
      requireValue(
        d.axes[a].unit === first.axes[a].unit,
        `${v.id}: overlaid ${a} units differ; use separate views or explicitly convert units`,
      );
      if (v[a]?.scale === "log")
        requireValue(
          d.bounds[a][0] > 0,
          `${v.id}: log ${a} requires positive coordinates`,
        );
    }
  }
}

export async function loadPackage(filename, options = {}) {
  filename = await fs.realpath(filename);
  const base = path.dirname(filename);
  const raw = await readRegularFile(filename,{field:'Report JSON',encoding:'utf8'});
  return loadDocument(JSON.parse(raw), { ...options, base, filename, packageRoot: base });
}

export async function loadDocument(
  doc,
  { base = process.cwd(), filename = null, store, previous, packageRoot } = {},
) {
  requireValue(
    doc && typeof doc === "object" && !Array.isArray(doc),
    "Package must be a JSON object",
  );
  checkReportMetadata(doc);
  validateReportDates(doc);
  reportStructure.parse(doc);
  requireValue(idOK(doc.id), "Package needs a stable id");
  requireValue(
    typeof doc.title === "string" && doc.title.trim(),
    "Package title required",
  );
  assertRecordDetails(doc, 'report');
  for (const section of ['sources', 'datasets', 'views', 'annotations', 'entities', 'assignment_alternatives', 'assets']) {
    if (Array.isArray(doc[section])) doc[section].forEach((record, index) => assertRecordDetails(record, section + '[' + index + ']'));
  }
  // Reject invalid view metadata before rendering molecules or loading arrays.
  for (const view of doc.views) viewContent.parse(view);
  const sources = unique(doc.sources ?? [], "sources");
  unique(doc.datasets ?? [], "datasets");
  unique(doc.views ?? [], "views");
  unique(doc.annotations ?? [], "annotations");
  const molecules = await loadMolecules(doc.molecules);
  const assets = await resolveAssets(doc.assets, base, store, {packageRoot});
  const requestedViews = doc.views ?? [];
  requireValue(
    requestedViews.length > 0,
    "At least one explicit view is required",
  );
  const datasets = new Map(), importCache = new Map();
  const decodedBudget={remaining:store?.maxCacheBytes??0,ids:new Set((doc.annotations??[]).filter(a=>a.integral&&(a.integral.mode??'computed')==='computed').map(a=>a.anchor?.dataset_id))};
  for (const record of doc.datasets ?? [])
    datasets.set(record.id, await loadDataset(record, sources, doc, base, store, importCache, decodedBudget));
  for (const view of requestedViews) {
    const selectionError = observationSelectionError(view, doc.annotations ?? []);
    requireValue(!selectionError, view.id + ": " + selectionError);
    requireValue(validGroupPath(view.group_path), view.id + ": group_path must be an array of at most 8 nonblank, trimmed labels of at most 120 characters");
    requireValue(
      typeof view.title === "string" && view.title.trim(),
      view.id + ": a tab title is required",
    );
    if (isMolecularView(view)) validateMolecularView(view, molecules, assets);
    else {
      if (view.kind === 'image') {
        requireValue(assets.some(a => a.id === view.asset_id), view.id + ': image view requires an existing asset_id');
        requireValue(typeof view.alt === 'string' && view.alt.trim(), view.id + ': image alt text required');
        requireValue(view.series === undefined, view.id + ': image views do not contain spectral series');
      } else validateView(view, datasets);
      if (view.molecule_ids !== undefined)
        moleculeIDs(view.molecule_ids, molecules, view.id, true);
    }
  }
  const views = await resolveMolecularDepictions(requestedViews.map((v) =>
    isMolecularView(v) || v.kind === 'image' || v.kind === 'table' ? v : resolveView(v, datasets),
  ), molecules);
  for (const a of doc.annotations ?? []) {
    annotationContent.parse(a);
    for (const field of ["title", "summary", ...["explanation"].filter(field => a[field] !== undefined)]) {
      requireValue(typeof a[field] === "string" && a[field].trim(),
        a.id + ": Annotation " + field + " must be nonblank text");
    }
    requireValue(a.anchor?.kind !== 'table' || a.integral === undefined && a.marker === undefined, 'Table observations do not support integrals or spectral marker placement');
    validateAnchor(a.anchor, datasets, assets, `Annotation ${a.id}.anchor`);
    requireValue(!a.anchor.asset_id || a.integral === undefined, 'Image observations cannot define numerical integrals');
    requireValue(a.classification === undefined || ["unclassified", "analyte", "non-analyte"].includes(a.classification),
      "Annotation classification must be unclassified, analyte or non-analyte");
    if (a.marker !== undefined) {
      requireValue(a.marker !== null && typeof a.marker === "object" && !Array.isArray(a.marker) &&
        Object.keys(a.marker).every(key => ["placement"].includes(key)) &&
        (a.marker.placement === undefined || ["auto", "above", "below", "at"].includes(a.marker.placement)),
        "Annotation marker placement must be auto, above, below or at; classification belongs on the annotation");
    }
    validateTargets(a.targets, molecules, `Annotation ${a.id}.targets`);
  }
  validateEvidence(doc, molecules, datasets);
  const integralKey=hash(JSON.stringify((doc.annotations??[]).filter(a=>a.integral!==undefined).map(a=>[a.id,a.anchor,a.integral,datasets.get(a.anchor.dataset_id)?.fingerprint])));
  const integrals=previous?.integralKey===integralKey?previous.integrals:measureIntegrals(doc.annotations??[],datasets);
  const authored={...doc,molecules:Object.fromEntries([...molecules].map(([id,m])=>[id,storedMolecule(m)])),
    ...(assets.length?{assets:assets.map(asset=>store?assetMetadata(asset):asset)}:{}),
    datasets:[...datasets.values()].map(({bounds,fingerprint,lengths,data_ref,...d})=>({...d,data:data_ref??d.data}))};
  const revision=reportRevision({doc:authored,datasets,assets});
  return {
    integrals, integralKey, store,
    assets,
    molecules,
    filename,
    doc: authored,
    views,
    datasets,
    revision,
  };
}
function canonicalJSON(value){return JSON.stringify(value,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(key=>[key,v[key]])):v);}
// Saved manifests contain everything needed to recover the accepted revision.
// Rebuilding a library index must not decode samples or regenerate molecules.
export function storedReportRevision(doc){
  if(!(doc.datasets??[]).every(d=>d.kind==='table'||['trace','grid'].includes(d.kind)&&(d.kind==='grid'?['x','y','z']:['x','y']).every(key=>isBlobRef(d.data?.[key])))||!(doc.assets??[]).every(a=>a.blob&&a.sha256))return null;
  return reportRevision({doc,datasets:new Map((doc.datasets??[]).map(d=>[d.id,{fingerprint:datasetFingerprint(d,doc,d.data,true)}])),assets:doc.assets??[]});
}
export function reportRevision(pkg) {
  const identity=crypto.createHash('sha256');
  identity.update(canonicalJSON({...pkg.doc,datasets:(pkg.doc.datasets??[]).map(({data,...d})=>d),assets:pkg.doc.assets?.map(({data,...a})=>a)}));
  for(const dataset of pkg.datasets.values())identity.update(dataset.fingerprint);
  for(const asset of pkg.assets)identity.update(asset.sha256);
  return identity.digest('hex');
}
export function summary(pkg) {
  return {
    ...pkg.doc,
    ...(pkg.assets?.length ? {assets:pkg.store?pkg.assets.map(assetMetadata):pkg.assets} : {}),
    views: pkg.views,
    annotations: projectedAnnotations(pkg),
    molecules: Object.fromEntries(pkg.molecules),
    integrals: [...pkg.integrals.values()].map(
      ({ x, cumulative, absoluteArea, ...result }) => result,
    ),
    revision: pkg.revision,
    datasets: [...pkg.datasets.values()].map(({ data, ...d }) => ({
      ...d,
      ...(d.kind === 'table' ? {row_count:data.rows.length} : {lengths: Object.fromEntries(
        Object.entries(d.lengths ?? {}).map(([k, length]) => [k, length]),
      )}),
    })),
  };
}

// Resolve only numerical file inputs. Vendor files remain provenance, never executed.
export async function resolveDatasetFiles(records, base, store) {
  const directory = await fs.realpath(base);
  return Promise.all(
    records.map(async (record) => record.kind === 'table' ? record : ({
      ...record,
      data: Object.fromEntries(
        await Promise.all(
          Object.entries(record.data ?? {}).map(async ([key, value]) => [
            key,
            store ? await store.putArray(value, directory, record.id+"."+key, {gaps:record.kind==='trace'&&key==='y'}) : await readArray(value, directory, record.id + "." + key),
          ]),
        ),
      ),
    })),
  );
}

export function materializedDocument(pkg) {
  // The authoritative document contains references in a managed library. Never
  // traverse lazy getters here: interpretation edits must not read the spectra.
  return {...pkg.doc};
}
