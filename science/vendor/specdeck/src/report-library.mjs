import {readOrganization} from './organization.mjs';
import {requireDirectory} from './file-input.mjs';
import {assertNoUpgrade} from './upgrade-state.mjs';
import {isBlobRef,ObjectStore} from './blob-store.mjs';
import {exportStoredReport, pinExport, collectUnusedObjects, recoverPendingDeletions, checkedReportBlobs} from './report-storage.mjs';
import {readReportSource} from './viewer-client.mjs';
import {reportDates,initializeReportDates,validateReportDates} from './report-dates.mjs';
import {checkReportMetadata} from './report-compatibility.mjs';
import {REPORT_FORMAT,REPORT_SCHEMA_VERSION} from './data-contract.mjs';
import {depictionWarnings} from './depiction-warnings.mjs';
import {moleculePNG} from './molecule-preview.mjs';
import {inspectTable} from './table-data.mjs';
import {inspectDataset} from './dataset-inspection.mjs';
const hasStoredEvidence=doc=>(doc.datasets??[]).every(d=>d.kind==='table'||Object.values(d.data??{}).every(isBlobRef))&&(doc.assets??[]).every(a=>a.blob);
// Durable report access does not require a browser or detached server. Each
// transaction holds a short cross-process lock; caches are checked against disk.
import fs from "node:fs/promises";
import path from "node:path";
import crypto from "node:crypto";
import {fork} from "node:child_process";
import {thumbnailSpec} from "./report-thumbnail.mjs";
import { applicationDataRoot } from "./paths.mjs";
import { acquireSessionLock } from "./session-lock.mjs";
import { readReportInput } from "./viewer-client.mjs";
import {
  loadPackage, loadDocument, reportRevision,
  materializedDocument,
  storedReportRevision,
  summary,
  hash,
  requireValue,
} from "./package.mjs";
import {
  atomic,
  readJSON,
  acceptReport,
} from "./report-state.mjs";
import { inspectPage } from "./report-operations.mjs";

import {MOLECULE_METHOD, molecularIndex, listMolecules, searchMolecules} from './molecule-search.mjs';
import {readDerivedCache, unavailableReport, withUnavailable, inFolder} from './library-discovery.mjs';

// Keep inspection and mutation exports identical, without rendered artwork.
function molecularRecord(molecule) {
  const {svg, width, height, ...record} = molecule;
  return record;
}
async function writeNewJSON(filename, value) {
  const contents = JSON.stringify(value);
  const handle = await fs.open(filename, 'wx', 0o600);
  try {
    await handle.writeFile(contents);
  } catch (error) {
    await handle.close();
    await fs.rm(filename, {force:true});
    throw error;
  }
  await handle.close();
}

// Computed once per process, not per report. A code/schema change retries cached failures.
const failureVersion = crypto.createHash('sha256');
for (const file of ['data-contract.mjs','report-dates.mjs','report-compatibility.mjs','report-schema-bundle.mjs','package.mjs','report-library.mjs','library-discovery.mjs','molecule-search.mjs'])
  failureVersion.update(await fs.readFile(new URL(file,import.meta.url)));
const failureKey = failureVersion.digest('hex');
const validFailure = value => value?.failureVersion===failureKey && typeof value.stamp==='string' &&
  value.failure && ['report_id','reason','code'].every(k=>typeof value.failure[k]==='string') &&
  [value.failure.title,value.failure.diagnostic].every(v=>v===undefined||typeof v==='string') &&
  (!value.retryAt || Number.isFinite(value.retryAt));
const validCatalogue = value => {
  const row = value?.row;
  return typeof value?.stamp === 'string' && row &&
    ['report_id','id','title','revision','search_text'].every(key => typeof row[key] === 'string') &&
    ['created_at','updated_at'].every(key=>row[key]===null||typeof row[key]==='string'&&Number.isFinite(Date.parse(row[key]))) &&
    ['sources','datasets','observations','molecules'].every(key => Number.isSafeInteger(row.counts?.[key]) && row.counts[key] >= 0) &&
    Array.isArray(row.contents) && row.contents.every(v => typeof v === 'string') &&
    Array.isArray(row.search_fields) && row.search_fields.every(v => v && Object.hasOwn(searchWeights,v.field) && typeof v.text === 'string') &&
    typeof row.has_thumbnail === 'boolean' && Array.isArray(value.molecule_index?.records) &&
    value.molecule_index.records.every(r => r && ['molecule_id','title','source_smiles','structure_signature'].every(key => typeof r[key] === 'string'));
};
const validThumbnail = value => typeof value?.key === 'string' && (value.preview === null ||
  ['molecule','spectrum'].includes(value.preview?.kind) && typeof value.preview?.svg === 'string' && typeof value.preview?.title === 'string');

export const MAX_ARRAY_CHUNK = 65536;
// Bump the catalogue stamp when its derived metadata contract changes.
const fileStamp = stat => `9:${REPORT_FORMAT}:${REPORT_SCHEMA_VERSION}:${stat.ino}:${stat.mtimeMs}:${stat.size}`;
const searchText = text => text.normalize("NFKC").toLocaleLowerCase();

const searchWeights = {title:10, molecule:6, view:4, group:4, folder:4, source:2};
function searchFields(doc) {
  const fields = [], seen = new Set();
  const add = (field, text) => {
    if (typeof text !== "string" || !text.trim() || seen.has(field + "\0" + text)) return;
    seen.add(field + "\0" + text);fields.push({field,text});
  };
  add("title",doc.title);
  for (const view of doc.views ?? []) {
    add("view",view.title);
    for (const group of view.group_path ?? []) add("group",group);
  }
  for (const molecule of Object.values(doc.molecules ?? {})) add("molecule",molecule.title);
  for (const source of doc.sources ?? []) {
    for (const key of ["title","label","path"]) add("source",source.details?.[key]);
    if (Array.isArray(source.details?.files)) for (const file of source.details.files) add("source",file?.path);
  }
  return fields;
}
function rankReport(row, query, terms, folderName) {
  const patterns=terms.map(term=>new RegExp('(?<![\\p{L}\\p{N}])'+term.replace(/[.*+?^{}$()|[\]\\]/g,'\\$&')+'(?![\\p{L}\\p{N}])','u'));
  const fields = [...row.search_fields, ...(folderName ? [{field:"folder",text:folderName}] : [])];
  const matches = fields.map(value => ({...value, normalized:searchText(value.text)}))
    .map(value => ({...value, terms:terms.filter((term,i) => patterns[i].test(value.normalized))}))
    .filter(value => value.terms.length);
  if (!terms.every(term => matches.some(value => value.terms.includes(term)))) return null;
  const title=searchText(row.title);
  const score=(query && title===query ? 100 : query && title.includes(query) ? 20 : 0) +
    terms.reduce((sum,term) => sum + Math.max(...matches.filter(value => value.terms.includes(term)).map(value => searchWeights[value.field])),0);
  matches.sort((a,b) => b.terms.length-a.terms.length || searchWeights[b.field]-searchWeights[a.field]);
  const covered=new Set();
  const selected=matches.filter(value=>{
    if(value.terms.every(term=>covered.has(term))) return false;
    value.terms.forEach(term=>covered.add(term));return true;
  });
  const excerpts=selected.slice(0,3).map(({field,text,normalized,terms}) => {
    const start=text.length<=160 ? 0 : Math.max(0,normalized.indexOf(terms[0])-30);
    return {field,text:(start ? "…" : "") + text.slice(start,start+160) + (text.length>start+160 ? "…" : "")};
  });
  return {score,report:{report_id:row.report_id,title:row.title,...reportDates(row),
    folder_id:row.folder_id,folder_name:folderName ?? null,counts:row.counts,matches:excerpts}};
}

export class ReportLibrary {
  constructor(
    root = process.env.SPECDECK_LIBRARY_HOME ||
      path.join(applicationDataRoot(), "library"),
  ) {
    this.root = root;
    this.store=new ObjectStore(path.join(root,"objects"));
    this.cleanupTimer=null;
    this.scheduleCleanup(3600000);
    this.cache = new Map();
    this.catalogue = new Map();
    this.thumbnailJobs = new Map();
    this.thumbnailQueue = Promise.resolve();
  }
  catalogueStamp(stat) {return fileStamp(stat);}
  listMolecules(args) {return listMolecules(this,args);}
  searchMolecules(args) {return searchMolecules(this,args);}
  directory(id) {
    requireValue(/^[a-f0-9]{24}$/.test(id), "Invalid report_id");
    return path.join(this.root, id);
  }
  async locked(id, action, options) {
    const dir = this.directory(id);
    try {
      return await this.lockDirectory(dir, async directory => {await assertNoUpgrade(this.root);return action(directory);}, options);
    } catch (error) {
      if (error.code === "ENOENT") {
        // Missing files inside an existing report retain their original errors.
        try { await fs.stat(dir); }
        catch (directoryError) {
          if (directoryError.code === "ENOENT")
            throw Object.assign(new Error(`Report not found: ${id}`, {cause: error}), {
              code: "report_not_found",
              recovery: "Use list_reports to find an existing report.",
            });
        }
      }
      throw error;
    }
  }
  async lockDirectory(dir, action, {timeoutMs = 15000} = {}) {
    await requireDirectory(dir);
    const deadline = Date.now() + timeoutMs;
    let release;
    while (!release) {
      try {
        release = await acquireSessionLock(dir);
      } catch (error) {
        if (error.code !== "viewer_state_locked" || Date.now() >= deadline)
          throw error;
        await new Promise((r) => setTimeout(r, 25));
      }
    }
    try {
      return await action(dir);
    } finally {
      await release();
    }
  }
  async storageTransaction(action) {
    await fs.mkdir(this.root,{recursive:true,mode:0o700});
    return this.lockDirectory(this.root,async()=>{await this.organization();await recoverPendingDeletions(this.root);return action();},{timeoutMs:60000});
  }
  scheduleCleanup(delay=30000) {
    if(this.cleanupTimer)return;
    this.cleanupTimer=setTimeout(()=>{this.cleanupTimer=null;this.cleanup().catch(error=>console.error("SpecDeck cleanup deferred:",error.code??error.message)).finally(()=>this.scheduleCleanup(3600000));},delay);
    this.cleanupTimer.unref();
  }
  async cleanup({graceMs=3600000}={}) {
    return this.storageTransaction(()=>collectUnusedObjects(this.root,this.store,{graceMs}));
  }
  async snapshot(id,expected_revision,select=doc=>doc) {
    // Snapshot the accepted manifest without loading arrays, integrals or drawings.
    return this.storageTransaction(()=>this.locked(id,async dir=>{
      const doc=await readJSON(path.join(dir,'current.json'));
      checkedReportBlobs(doc);validateReportDates(doc);
      const revision=storedReportRevision(doc);
      requireValue(revision!==null,'Export requires a stored report');
      if(expected_revision!==undefined&&expected_revision!==revision)
        throw Object.assign(new Error('Revision conflict: the report changed since the supplied revision.'), {
          code:'revision_conflict', expected_revision, current_revision:revision,
          recovery:'Inspect the report again and retry with the current revision.',
        });
      const selected=select(doc);
      const release=await pinExport(this.root,selected);
      return {doc:selected,revision,release};
    }));
  }
  async dataset(id,{dataset_id,expected_revision,...options}) {
    const snapshot=await this.snapshot(id,expected_revision,doc=>{
      const dataset=(doc.datasets??[]).find(value=>value.id===dataset_id);
      requireValue(dataset,'Unknown dataset_id: '+dataset_id);
      return {datasets:[dataset]};
    });
    try {
      return await inspectDataset(snapshot.doc.datasets[0],this.store,{report_id:id,revision:snapshot.revision},options);
    } finally {
      await snapshot.release().catch(error=>console.error('Dataset protection cleanup deferred:',error.message));
    }
  }
  async export(id,output_dir,expected_revision) {
    const snapshot=await this.snapshot(id,expected_revision);
    try{
      const package_path=await exportStoredReport(snapshot,this.store,output_dir);
      return {report_id:id,revision:snapshot.revision,package_path};
    }finally{
      // A cleanup error must not misreport a completed export as failed. Keeping
      // the pin is conservative; a later collector can reclaim a dead owner.
      await snapshot.release().catch(error=>console.error('Export protection cleanup deferred:',error.message));
    }
  }
  async replace(id,input,expected_revision) {
    return this.storageTransaction(async()=>{
      const {doc,base,packageRoot}=await readReportSource(input);
      return this.mutateLocked(id,{base_revision:expected_revision,package:doc},false,{base,packageRoot});
    });
  }
  async open(input) {
    return this.storageTransaction(()=>this.openLocked(input));
  }
  async openLocked(input) {
    const requested = await readReportInput(input,{store:this.store});
    const id = hash(requested.filename || requested.doc.id).slice(0, 24),
      dir = this.directory(id);
    await requireDirectory(dir,{allowMissing:true});
    let saved=await readJSON(path.join(dir,'current.json'),null);
    requireValue(!saved||saved.id===requested.doc.id,'Report identity conflict');
    if(!saved){
      // Publish a complete directory; an interrupted initial import is not a report.
      const staging=path.join(this.root,'.import-report-'+crypto.randomUUID());
      await fs.mkdir(staging,{mode:0o700});
      try{
        requested.doc=initializeReportDates(materializedDocument(requested));requested.revision=reportRevision(requested);
        await atomic(path.join(staging,'current.json'),requested.doc);
        await atomic(path.join(staging,'info.json'),this.reference(id,{pkg:requested}));
        await fs.rename(staging,dir);
      }finally{await fs.rm(staging,{recursive:true,force:true});}
    }
    return this.locked(id,async()=>{
      if(!saved){
        const stat=await fs.stat(path.join(dir,"current.json"));
        await this.saveThumbnail(id,requested);
        this.cache.set(id,{stamp:`${stat.ino}:${stat.mtimeMs}:${stat.size}`,pkg:requested});
        while(this.cache.size>3)this.cache.delete(this.cache.keys().next().value);
      }
      const state=await this.load(id),result=this.reference(id,state);
      await atomic(path.join(dir,'info.json'),result);
      return {...result,reused:Boolean(saved),warnings:[...depictionWarnings(state.pkg), ...(saved ? ['Existing saved report reopened. Supplied content was not applied; use replace_report to apply changes.'] : [])]};
    });
  }

  reference(id, { pkg }) {
    return {
      report_id: id,
      id: pkg.doc.id,
      title: pkg.doc.title,
      ...reportDates(pkg.doc),
      revision: pkg.revision,
    };
  }
  async list({ offset = 0, limit = 50, query = "", sort = "updated", folder = "all" } = {}) {
    requireValue(
      Number.isInteger(offset) &&
        offset >= 0 &&
        Number.isInteger(limit) &&
        limit > 0 &&
        limit <= 100,
      "Invalid pagination",
    );
    requireValue(typeof query === "string" && query.length <= 256, "Invalid search query");
    requireValue(["updated", "oldest", "title"].includes(sort), "Invalid sort order");
    const organization = await readOrganization(this.root,{allowLegacyRead:true});
    const library_notice = organization.format_version === undefined
      ? {code:'library_upgrade_required',message:'The library folder index needs upgrading before changes can be saved. Compatible reports can still be read.'} : undefined;
    requireValue(["all", "unfiled", "trash"].includes(folder) || Object.hasOwn(organization.folders, folder), "Unknown folder");
    const {rows, unavailable_reports} = await this.catalogueRows(organization);
    rows.sort((a, b) => (sort === "title" ? a.title.localeCompare(b.title, undefined, {numeric:true, sensitivity:"base"})
      : sort === "oldest" ? (a.updated_at??'').localeCompare(b.updated_at??'') : (b.updated_at??'').localeCompare(a.updated_at??'')) || a.report_id.localeCompare(b.report_id));
    const active = rows.filter(row => !row.deleted_at);
    const statistics = active.reduce((sum, row) => {
      for (const key of ["sources", "datasets", "observations", "molecules"]) sum[key] += row.counts[key];
      return sum;
    }, {reports: active.length, sources: 0, datasets: 0, observations: 0, molecules: 0});
    const search = searchText(query.trim());
    const matches = rows.filter(row => (folder === "trash" ? Boolean(row.deleted_at) : !row.deleted_at &&
      (folder === "all" || (folder === "unfiled" ? !row.folder_id : row.folder_id === folder))) &&
      (!search || row.search_text.includes(search)));
    const folders = Object.entries(organization.folders).map(([id, name]) => ({id, name,
      count: active.filter(row => row.folder_id === id).length})).sort((a,b) => a.name.localeCompare(b.name));
    return {reports: matches.slice(offset, offset + limit).map(({search_text, search_fields, ...row}) => row), total: matches.length, statistics, folders, trash_count: rows.length - active.length, ...withUnavailable(unavailable_reports), ...(library_notice ? {library_notice} : {})};
  }
  async search({query="",folder="all",updated_since,updated_until,datasets_min,datasets_max,offset=0,limit=10} = {}) {
    requireValue(typeof query === "string" && query.length <= 256, "Invalid search query");
    requireValue(Number.isInteger(offset) && offset>=0 && Number.isInteger(limit) && limit>=1 && limit<=100, "Invalid pagination");
    for (const count of [datasets_min,datasets_max]) requireValue(count===undefined || Number.isSafeInteger(count) && count>=0, "Dataset count must be a nonnegative integer");
    requireValue(datasets_min===undefined || datasets_max===undefined || datasets_min<=datasets_max, "datasets_min must not exceed datasets_max");
    const date = value => {
      if (value===undefined) return undefined;
      requireValue(typeof value === "string" && /^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/.test(value) && Number.isFinite(Date.parse(value)), "Modification dates must be ISO timestamps with a timezone");
      return Date.parse(value);
    };
    const since=date(updated_since), until=date(updated_until);
    requireValue(since===undefined || until===undefined || since<=until, "updated_since must not exceed updated_until");
    const organization=await this.organization();
    requireValue(["all","unfiled","trash"].includes(folder) || Object.hasOwn(organization.folders,folder), "Unknown folder");
    const normalized=searchText(query.trim()), terms=[...new Set(normalized.split(/\s+/).filter(Boolean))];
    const {rows, unavailable_reports}=await this.catalogueRows(organization,{folder}), results=[];
    for (const row of rows) {
      if (folder==="trash" ? !row.deleted_at : row.deleted_at || !(folder==="all" || (folder==="unfiled" ? !row.folder_id : row.folder_id===folder))) continue;
      const count=row.counts.datasets, modified=Date.parse(row.updated_at);
      if ((since!==undefined || until!==undefined) && !Number.isFinite(modified)) continue;
      if (datasets_min!==undefined && count<datasets_min || datasets_max!==undefined && count>datasets_max || since!==undefined && modified<since || until!==undefined && modified>until) continue;
      const match=rankReport(row,terms.join(" "),terms,organization.folders[row.folder_id]);
      if (match) results.push(match);
    }
    results.sort((a,b) => b.score-a.score || (b.report.updated_at??'').localeCompare(a.report.updated_at??'') || a.report.report_id.localeCompare(b.report.report_id));
    const reports=results.slice(offset,offset+limit).map(value=>value.report);
    return {reports,total:results.length,offset,limit,next_offset:offset+reports.length<results.length ? offset+reports.length : null,...withUnavailable(unavailable_reports)};
  }
  async catalogueRows(organization, {report_id, folder} = {}) {
    let names;
    try {
      names = await fs.readdir(this.root);
      if(names.some(name=>name.startsWith(".deleting-"))){await this.storageTransaction(()=>{});names=await fs.readdir(this.root);}
    } catch (e) {
      if (e.code !== "ENOENT") throw e;
      names = [];
    }
    const rows = [], unavailable_reports = [];
    if (report_id !== undefined) this.directory(report_id);
    const ids = report_id === undefined ? names.filter(n => /^[a-f0-9]{24}$/.test(n)) : [report_id];
    for (const id of this.catalogue.keys()) if (!names.includes(id)) this.catalogue.delete(id);
    for (const id of ids) {
      if (folder !== undefined && !inFolder(organization,id,folder)) continue;
      let info;
      try {
        const row = await this.locked(id, async dir => {
          info = await readJSON(path.join(dir, "info.json"), null);
          requireValue(info?.report_id === id && ['id','title','revision'].every(key => typeof info[key] === 'string'), "Invalid report metadata");
          const filename = path.join(dir, "current.json");
          const stat = await fs.stat(filename);
          const stamp = fileStamp(stat);
          const cached = await this.readCatalogue(id);
          if (validFailure(cached) && cached.stamp===stamp && (!cached.retryAt || cached.retryAt>Date.now())) {
            this.rememberSummary(id,cached);
            if(report_id!==undefined)throw Object.assign(new Error(cached.failure.diagnostic||cached.failure.reason),{code:cached.failure.code,diagnostic:cached.failure.diagnostic});
            unavailable_reports.push({...cached.failure, title:info.title});
            return null;
          }
          if (cached?.stamp === stamp && cached.molecule_index?.version === MOLECULE_METHOD.version && cached.molecule_index?.rdkit_version === MOLECULE_METHOD.rdkit_version) {
            this.rememberSummary(id, cached);
            return cached.row;
          }
          // Index older or externally changed reports once. Subsequent browsing
          // uses the small saved summary, without parsing spectral arrays.
          try {
            const doc=await readJSON(filename),revision=storedReportRevision(doc);
            if(revision&&revision!==info.revision){info={...info,revision};await atomic(path.join(dir,'info.json'),info);}
            return await this.saveSummary(id, info, doc, stat);
          } catch(error) {
            const failure=unavailableReport(id,error,info.title);
            const permanent=['report_upgrade_required','invalid_report','unsupported_report_format','unsupported_report_schema','invalid_report_json'].includes(failure.code);
            const value={stamp,failureVersion:failureKey,failure,...(!permanent?{retryAt:Date.now()+30000}:{})};
            this.rememberSummary(id,value);
            if(permanent) await atomic(path.join(dir,'catalogue.json'),value).catch(()=>{});
            throw error;
          }
        }, report_id === undefined ? {timeoutMs:250} : undefined);
        if (row) rows.push({...row, folder_id: organization.reports[id]?.folder_id ?? null, deleted_at: organization.reports[id]?.deleted_at ?? null});
      } catch (error) {
        if (report_id !== undefined || error.code === 'library_upgrade_incomplete') throw error;
        unavailable_reports.push(unavailableReport(id,error,info?.title));
      }
    }
    return {rows, unavailable_reports};
  }
  async readCatalogue(id) {
    const cached = this.catalogue.get(id);
    if (validCatalogue(cached) && cached.row.report_id === id || validFailure(cached) && cached.failure.report_id===id) return cached;
    this.catalogue.delete(id);
    return readDerivedCache(path.join(this.directory(id),'catalogue.json'), value => validCatalogue(value) && value.row.report_id === id || validFailure(value) && value.failure.report_id===id);
  }
  rememberSummary(id, value) {
    this.catalogue.set(id, value);
    if (this.catalogue.size > 256) this.catalogue.delete(this.catalogue.keys().next().value);
  }
  async saveSummary(id, info, doc, stat) {
    const dir = this.directory(id);
    stat ??= await fs.stat(path.join(dir, "current.json"));
    checkReportMetadata(doc);
    validateReportDates(doc);
    const views = doc.views ?? [];
    const molecules = Object.values(doc.molecules ?? {});
    const contents = views.map(v => v.group_path?.[0] ?? v.title);
    // The viewer supplies a default molecule tab when none was authored.
    if (molecules.length && !views.some(v => v.kind === "molecules" || v.kind === "scheme")) contents.push("Molecules");
    const terms = [doc.title, ...views.flatMap(v => [v.title, ...(v.group_path ?? [])]),
      ...molecules.map(m => m.title).filter(Boolean), ...contents];
    const row = {
      ...info, report_id:id, title:doc.title, ...reportDates(doc),
      counts: {
        sources:(doc.sources ?? []).length,
        datasets:(doc.datasets ?? []).length,
        observations:(doc.annotations ?? []).length,
        molecules:Object.keys(doc.molecules ?? {}).length,
      },
      has_thumbnail: await fs.access(path.join(dir, "thumbnail.json")).then(() => true, () => false),
      contents: [...new Set(contents)],
      search_text: [...new Set(terms.map(searchText))].join("\n"),
      search_fields: searchFields(doc),
    };
    const previous=await this.readCatalogue(id);
    const value = {stamp:fileStamp(stat), row, molecule_index:molecularIndex(doc,previous?.molecule_index)};
    this.rememberSummary(id, value);
    try {await atomic(path.join(dir, "catalogue.json"), value);}
    catch (error) {console.error("SpecDeck catalogue cache unavailable:", error.code ?? "write_failed");}
    return row;
  }
  async saveThumbnail(id, pkg) {
    // Reuse already rendered molecules and unchanged previews; annotation and
    // report-title edits do not regenerate or rewrite the thumbnail.
    try {
      const filename=path.join(this.directory(id), "thumbnail.json");
      const spec=thumbnailSpec(pkg),saved=await readDerivedCache(filename,validThumbnail);
      if(saved?.key!==spec.key)await atomic(filename,{key:spec.key,preview:spec.create()});
      await this.saveSummary(id, this.reference(id, {pkg}), pkg.doc);
    } catch (error) {
      console.error("SpecDeck preview cache unavailable:", error.code ?? "write_failed");
    }
  }
  async thumbnail(id) {
    await assertNoUpgrade(this.root);
    const dir=this.directory(id),filename=path.join(dir,"thumbnail.json");
    const saved=await readDerivedCache(filename,validThumbnail);
    if(saved?.preview)return saved.preview;
    if(this.thumbnailJobs.has(id))return this.thumbnailJobs.get(id);
    // One background renderer per server. Visible rows request first; repeat
    // requests share the job. Large old JSON files never block the MCP loop.
    const job=this.thumbnailQueue.then(async()=>{
      await assertNoUpgrade(this.root);
      const existing=await readDerivedCache(filename,validThumbnail);
      if(existing?.preview)return existing.preview;
      const current=path.join(dir,"current.json"),stamp=fileStamp(await fs.stat(current));
      const result=await new Promise((resolve,reject)=>{
        const worker=fork(new URL('./report-thumbnail-worker.mjs',import.meta.url),[current],{stdio:['ignore','ignore','pipe','ipc'],execArgv:[]});
        worker.stderr.resume();
        const timeout=setTimeout(()=>finish(new Error('Thumbnail preparation timed out')),90000);
        let settled=false;
        function finish(error,value){if(settled)return;settled=true;clearTimeout(timeout);worker.kill();error?reject(error):resolve(value);}
        worker.once('message',value=>finish(value.error?new Error(value.error):null,value));
        worker.once('error',error=>finish(error));
        worker.once('exit',()=>finish(new Error('Thumbnail worker exited without a preview')));
      });
      return this.locked(id,async()=>{
        if(fileStamp(await fs.stat(current))!==stamp)return null; // A newer edit won.
        await atomic(filename,result);
        const summary=await readJSON(path.join(dir,"catalogue.json"),null);
        if(summary?.stamp===stamp && summary.row){summary.row.has_thumbnail=Boolean(result.preview);await atomic(path.join(dir,"catalogue.json"),summary);}
        this.catalogue.delete(id);
        return result.preview;
      });
    });
    this.thumbnailJobs.set(id,job);
    this.thumbnailQueue=job.catch(()=>{});
    try {return await job;} finally {this.thumbnailJobs.delete(id);}
  }
  async organization() {
    return readOrganization(this.root);
  }
  async organize({action, report_id, report_ids, folder_id, name, expected_revision}) {
    if (["rename_report", "create_folder", "rename_folder"].includes(action)) {
      requireValue(typeof name === "string" && name.trim().length > 0 && name.trim().length <= 200, "Name must contain 1–200 characters");
      name = name.trim();
    }
    if (action === "rename_report") {
      requireValue(typeof expected_revision === "string", "Report revision required");
      return this.mutate(report_id, {base_revision:expected_revision, edit:{title:name}});
    }
    requireValue(["create_folder", "rename_folder", "delete_folder", "move_reports", "trash_reports", "restore_reports", "delete_reports"].includes(action), "Unknown library action");
    await fs.mkdir(this.root, {recursive:true, mode:0o700});
    return this.storageTransaction(async () => {
      const data = await this.organization();
      if (action.endsWith("_reports")) {
        requireValue(Array.isArray(report_ids) && report_ids.length >= 1 && report_ids.length <= 100, "Provide 1–100 report_ids");
        requireValue(report_ids.every(id => typeof id === "string" && /^[a-f0-9]{24}$/.test(id)), "Invalid report_ids: expected 24-character lowercase hexadecimal IDs");
        const ids = [...new Set(report_ids)];
        if (action === "move_reports") requireValue(folder_id === null || (typeof folder_id === "string" && Object.hasOwn(data.folders, folder_id)), "Unknown folder");
        for (const id of ids) {
          requireValue(await readJSON(path.join(this.directory(id), "info.json"), null), `Unknown report: ${id}`);
          if(action === "delete_reports")requireValue(data.reports[id]?.deleted_at,"Move the report to Trash before permanent deletion: "+id);
          if (action === "move_reports") requireValue(!data.reports[id]?.deleted_at, `Restore the report before moving it: ${id}`);
        }
        let changed = 0;
        if(action==='delete_reports'){
          // Acquire every report lock before making any change to the batch.
          const ordered=[...ids].sort(),staged=[];
          const withLocks=(index,action)=>index===ordered.length?action():this.locked(ordered[index],()=>withLocks(index+1,action));
          return withLocks(0,async()=>{
            // Validate the entire batch before moving any report or committing Trash changes.
            for(const id of ordered)checkedReportBlobs(await readJSON(path.join(this.directory(id),'current.json')));
            try{
              for(const id of ordered){const from=this.directory(id),to=path.join(this.root,'.deleting-'+id+'-'+crypto.randomUUID());await fs.rename(from,to);staged.push({id,from,to});delete data.reports[id];}
              await atomic(path.join(this.root,'organization.json'),data);
            }catch(error){for(const entry of [...staged].reverse())await fs.rename(entry.to,entry.from);throw error;}
            for(const entry of staged){this.cache.delete(entry.id);this.catalogue.delete(entry.id);}
            // The batch is committed. Interrupted physical cleanup is recoverable.
            await recoverPendingDeletions(this.root).catch(()=>{});
            this.scheduleCleanup();return {ok:true,changed:ids.length,unchanged:0};
          });
        }
        const deletedAt = new Date().toISOString();
        for (const id of ids) {
          const record = data.reports[id] ?? {};
          if (action === "move_reports") {
            if ((record.folder_id ?? null) === folder_id) continue;
            record.folder_id = folder_id;
          } else if (action === "trash_reports") {
            if (record.deleted_at) continue;
            record.deleted_at = deletedAt;
          } else {
            if (!record.deleted_at) continue;
            delete record.deleted_at;
          }
          data.reports[id] = record;
          changed++;
        }
        if (changed) await atomic(path.join(this.root, "organization.json"), data);
        return {ok:true, changed, unchanged:ids.length - changed};
      } else if (action === "create_folder") {
        requireValue(!Object.values(data.folders).some(value => value.toLocaleLowerCase() === name.toLocaleLowerCase()), "A folder with this name already exists");
        folder_id = crypto.randomUUID();
        data.folders[folder_id] = name;
      } else {
        requireValue(Object.hasOwn(data.folders, folder_id), "Unknown folder");
        if (action === "rename_folder") {
          requireValue(!Object.entries(data.folders).some(([id,value]) => id !== folder_id && value.toLocaleLowerCase() === name.toLocaleLowerCase()), "A folder with this name already exists");
          data.folders[folder_id] = name;
        } else {
          delete data.folders[folder_id];
          for (const record of Object.values(data.reports)) if (record.folder_id === folder_id) record.folder_id = null;
        }
      }
      await atomic(path.join(this.root, "organization.json"), data);
      return {ok:true, ...(folder_id ? {folder_id} : {})};
    });
  }
  async load(id) {
    const dir = this.directory(id),
      filename = path.join(dir, "current.json");
    const stat = await fs.stat(filename);
    const stamp = `${stat.ino}:${stat.mtimeMs}:${stat.size}`;
    let cached = this.cache.get(id);
    if (!cached || cached.stamp !== stamp) {
      const doc=await readJSON(filename);
      const managed=hasStoredEvidence(doc);
      const pkg=await loadDocument(doc,{base:dir,filename,...(managed?{store:this.store}:{})});
      pkg.store=this.store; // Subsequent writes retain evidence under the storage lock.
      cached={stamp,pkg};
      // Opening bypasses discovery failures; saveThumbnail also refreshes the catalogue.
      await this.saveThumbnail(id, cached.pkg);
      this.cache.delete(id);
      this.cache.set(id, cached);
      while (this.cache.size > 3)
        this.cache.delete(this.cache.keys().next().value);
    }
    else if(this.catalogue.get(id)?.failure) {
      // Explicit opening can recover an indexing failure even with a warm package.
      await this.saveThumbnail(id,cached.pkg);
    }
    return cached;
  }
  async access(id, action) {
    return this.locked(id, async (dir) => action(await this.load(id), dir));
  }
  // Read narrative metadata without resolving external arrays, measuring integrals or rendering molecules.
  async note(id) {
    return this.locked(id, async dir => {
      const doc = await readJSON(path.join(dir, "current.json"));
      checkReportMetadata(doc);
      return Object.fromEntries(['title','summary','explanation']
        .filter(field => doc[field] !== undefined).map(field => [field, doc[field]]));
    });
  }
  async inspect(id, query) {
    return this.access(id, (s) => inspectPage(s.pkg, query));
  }
  async state(id, known) {
    return this.access(id, (s) => {
      const version = s.pkg.revision;
      return version === known
        ? { unchanged: true, version }
        : { ...summary(s.pkg), report_id: id, version };
    });
  }
  async molecule(id, moleculeId, options = {}) {
    return this.access(id, async (s) => {
      requireValue(
        options.expected_revision === undefined ||
          options.expected_revision === s.pkg.revision,
        "Revision conflict; inspect the current molecule",
      );
      const molecule = s.pkg.molecules.get(moleculeId);
      if (!molecule)
        throw Object.assign(new Error(`Unknown molecule: ${moleculeId}`), {
          code: "unknown_molecule",
          molecule_id: moleculeId,
          recovery:
            "Use an existing molecule ID from inspect_report with section molecules.",
        });
      const record = molecularRecord(molecule);
      const result = { revision: s.pkg.revision, molecule: record };
      // Render the same saved artwork/revision as the inspected graph. Render
      // before exporting so a failed preview cannot leave a half-successful call.
      const previewPNG = options.preview ? await moleculePNG(molecule.svg) : undefined;
      if (options.export_path !== undefined) {
        requireValue(
          path.isAbsolute(options.export_path),
          "export_path must be absolute",
        );
        await writeNewJSON(options.export_path, result);
        return {
          revision: s.pkg.revision,
          export_path: options.export_path,
          molecule_id: moleculeId,
          atom_count: record.atoms.length,
          fingerprint: record.fingerprint,
          ...(previewPNG ? {previewPNG} : {}),
        };
      }
      return previewPNG ? {...result, previewPNG} : result;
    });
  }
  async mutate(id, body, edit = true, options = {}) {
    return this.storageTransaction(()=>this.mutateLocked(id,body,edit,options));
  }
  async mutateLocked(id, body, edit = true, options = {}) {
    if (options.export_path !== undefined) {
      requireValue(path.isAbsolute(options.export_path), 'export_path must be absolute');
      requireValue(edit && body.edit?.molecules, 'Molecule export requires submitted molecules');
    }
    return this.access(id, async (s, dir) => {
      const { document, accepted, receipt } = await acceptReport(
        s.pkg,
        body,
        options.base ?? dir,
        edit,
        {packageRoot:options.packageRoot},
      );
      if (accepted !== s.pkg) {
        await atomic(path.join(dir, "current.json"), document);
        const stat=await fs.stat(path.join(dir,"current.json"));
        this.cache.set(id,{stamp:stat.ino+":"+stat.mtimeMs+":"+stat.size,pkg:accepted});
        this.scheduleCleanup();
        try {
          await atomic(path.join(dir, "info.json"), this.reference(id, {pkg:accepted}));
          await this.saveThumbnail(id, accepted);
        } catch {
          receipt.warnings.push('Report saved at the returned revision; library metadata or thumbnail refresh failed. Reopen the report to refresh it.');
        }
      }
      if (options.export_path !== undefined) {
        try {
          const molecules = Object.fromEntries(Object.keys(body.edit.molecules).map(
            key => [key, molecularRecord(accepted.molecules.get(key))],
          ));
          await writeNewJSON(options.export_path, {revision:receipt.revision, molecules});
          receipt.export_path = options.export_path;
        } catch (error) {
          receipt.warnings.push('Molecules saved, but export failed: ' + error.message + '. Use inspect_molecule to retrieve the stored records; do not repeat the update.');
        }
      }
      return receipt;
    });
  }
  async table(id, query, options) {return this.access(id,s=>inspectTable(s.pkg,query,options));}
  async asset(id,assetId,revision) {
    return this.access(id,({pkg})=>{
      requireValue(revision===pkg.revision,'Report changed while loading data; refresh the view');
      const asset=pkg.assets.find(a=>a.id===assetId);requireValue(asset,'Unknown report asset');
      return {mime_type:asset.mime_type,data:asset.data};
    });
  }
  async array(id, datasetId, axis, revision, offset, count) {
    requireValue(
      Number.isSafeInteger(offset) &&
        offset >= 0 &&
        Number.isSafeInteger(count) &&
        count > 0 &&
        count <= MAX_ARRAY_CHUNK,
      "Invalid array chunk",
    );
    return this.access(id, (s) => {
      requireValue(
        revision === s.pkg.revision,
        "Report changed while loading data; refresh the view",
      );
      requireValue(["x", "y", "z"].includes(axis), "Unknown array axis");
      const dataset=s.pkg.datasets.get(datasetId);
      if(dataset?.data_ref?.[axis])return this.store.arrayChunk(dataset.data_ref[axis],offset,count);
      const values = dataset?.data[axis];
      requireValue(values && offset < values.length, "Unknown array or offset");
      const length = Math.min(count, values.length - offset),
        bytes = Buffer.allocUnsafe(length * 8);
      for (let i = 0; i < length; i++)
        bytes.writeDoubleLE(
          values[offset + i] === null ? NaN : values[offset + i],
          i * 8,
        );
      return bytes;
    });
  }
}
