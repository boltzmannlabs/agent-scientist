// A derived catalogue only: authoritative structures and atom IDs stay in reports.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {readyRuntime} from './ready-runtime.mjs';
import {scienceEnvironment, runtimeHome} from './science-runtime.mjs';
import {atomic} from './report-state.mjs';
import {unavailableReport, withUnavailable} from './library-discovery.mjs';

export const MOLECULE_METHOD = Object.freeze({version:1, rdkit_version:'2026.03.4', identity:'canonical isomeric CXSMILES', fingerprint:'Morgan', radius:2, bits:2048, chirality:true, metric:'Tanimoto'});
const signature = text => crypto.createHash('sha256').update(text).digest('hex');
const check = (ok,message,extra={}) => {if(!ok)throw Object.assign(new Error(message),extra);};
const sameMethod = index => index?.version===MOLECULE_METHOD.version && index?.rdkit_version===MOLECULE_METHOD.rdkit_version;
const derived = record => ({canonical_structure:record.canonical_structure,formula:record.formula,similarity_fingerprint:record.similarity_fingerprint});
const ready = record => typeof record.canonical_structure==='string' && typeof record.formula==='string' &&
  typeof record.similarity_fingerprint==='string' && /^[A-Za-z0-9+/]{342}==$/.test(record.similarity_fingerprint);

export function molecularIndex(doc, previous) {
  const reusable = new Map(sameMethod(previous) ? previous.records.filter(ready).map(r=>[r.structure_signature,r]) : []);
  return {version:MOLECULE_METHOD.version,rdkit_version:MOLECULE_METHOD.rdkit_version,
    records:Object.entries(doc.molecules??{}).map(([molecule_id,m])=>{
      const structure_signature=signature(m.smiles), old=reusable.get(structure_signature);
      return {molecule_id,title:m.title??molecule_id,source_smiles:m.smiles,structure_signature,...(old?derived(old):{})};
    })};
}

export async function calculateStructures(smiles) {
  if(!smiles.length)return [];
  const runtime=await readyRuntime(), env=await scienceEnvironment(runtimeHome());
  const result=await new Promise((resolve,reject)=>{
    const child=spawn(runtime.python,['-I',fileURLToPath(new URL('./molecule_search.py',import.meta.url))],{env,windowsHide:true,stdio:['pipe','pipe','pipe']});
    let stdout='', stderr='', oversized=false;
    const timer=setTimeout(()=>child.kill(),60000);
    child.stdin.on('error',()=>{});
    child.stdout.on('data',chunk=>{stdout+=chunk;if(stdout.length>64*1024*1024){oversized=true;child.kill();}});
    child.stderr.on('data',chunk=>{stderr=(stderr+chunk).slice(-2000);});
    child.once('error',error=>{clearTimeout(timer);reject(error);});
    child.once('close',code=>{
      clearTimeout(timer);
      if(code!==0)return reject(new Error(oversized?'Molecule search worker response exceeds its limit':'Molecule search worker failed or timed out'));
      try {resolve(JSON.parse(stdout));}catch {reject(new Error('Invalid molecule search worker response'));}
    });
    child.stdin.end(JSON.stringify(smiles));
  });
  check(result.rdkit_version===MOLECULE_METHOD.rdkit_version,'Molecule search runtime version differs from the index definition');
  check(Array.isArray(result.records) && result.records.length===smiles.length &&
    result.records.every(r=>r && typeof r==='object' && !Array.isArray(r)), 'Invalid molecule search worker response');
  return result.records;
}

async function scope(library,{report_id,folder}) {
  check(!(report_id!==undefined && folder!==undefined),'Supply report_id OR folder');
  const organization=await library.organization();
  if(report_id!==undefined)library.directory(report_id);
  if(report_id===undefined) {
    folder??='all';
    check(['all','unfiled','trash'].includes(folder)||Object.hasOwn(organization.folders,folder),'Unknown folder; use list_reports to find folder IDs');
  }
  const {rows,unavailable_reports}=await library.catalogueRows(organization,{report_id,folder});
  return {organization,rows,unavailable_reports};
}
async function indexedRecords(library,args) {
  const {organization,rows,unavailable_reports:discoveryFailures}=await scope(library,args), snapshots=[];
  const unavailable_reports=[...discoveryFailures];
  const lockOptions=args.report_id===undefined ? {timeoutMs:250} : undefined;
  const unavailable=(report_id,error)=>{
    if(args.report_id!==undefined)throw error;
    unavailable_reports.push(unavailableReport(report_id,error));
  };
  for(const row of rows) {
    try {
      const snapshot=await library.locked(row.report_id,async dir=>{
        const cached=await library.readCatalogue(row.report_id);
        check(cached && sameMethod(cached.molecule_index),'Molecular catalogue changed; retry the search');
        check(Array.isArray(cached.molecule_index.records) && cached.molecule_index.records.every(r=>r &&
          typeof r.molecule_id==='string' && typeof r.source_smiles==='string' && typeof r.structure_signature==='string'),
          'Invalid molecular catalogue records');
        return {row:{...cached.row,folder_id:row.folder_id,deleted_at:row.deleted_at},cached};
      },lockOptions);
      snapshots.push(snapshot);
    } catch(error) {unavailable(row.report_id,error);}
  }
  const missing=new Map();
  for(const {cached} of snapshots)for(const r of cached.molecule_index.records)if(!ready(r))missing.set(r.structure_signature,r);
  // Runtime setup, worker failures and malformed whole responses are global failures.
  const inputs=[...missing.values()], computed=await calculateStructures(inputs.map(r=>r.source_smiles));
  const completed=new Map();
  computed.forEach((value,i)=>completed.set(inputs[i].structure_signature,value));
  const output=[];
  for(const {row,cached} of snapshots) {
    try {
      const records=cached.molecule_index.records.map(r=>{
        if(ready(r))return r;
        const value=completed.get(r.structure_signature);
        check(value && !value.error && ready(value),`Cannot index molecule ${r.molecule_id}: ${value?.error??'Invalid search record'}`,
          {code:'molecule_index_failed',report_id:row.report_id,molecule_id:r.molecule_id,recovery:'Inspect the molecule. No report contents were changed.'});
        return {...r,...derived(value)};
      });
      await library.locked(row.report_id,async dir=>{
        const stat=await fs.stat(path.join(dir,'current.json'));
        check(cached.stamp===library.catalogueStamp(stat),'Report changed during molecule search; retry the search',{code:'revision_conflict',report_id:row.report_id});
        if(cached.molecule_index.records.some(r=>!ready(r))) {
          const next={...cached,molecule_index:{...cached.molecule_index,records}};
          await atomic(path.join(dir,'catalogue.json'),next);library.rememberSummary(row.report_id,next);
        }
      },lockOptions);
      for(const r of records)output.push({report_id:row.report_id,report_title:row.title,revision:row.revision,
        folder_id:row.folder_id,folder_name:organization.folders[row.folder_id]??null,...r});
    } catch(error) {unavailable(row.report_id,error);}
  }
  return {records:output,unavailable_reports};
}

function paging({offset=0,limit=20}) {
  check(Number.isSafeInteger(offset)&&offset>=0&&Number.isSafeInteger(limit)&&limit>=1&&limit<=100,'Use offset >= 0 and limit between 1 and 100');
  return {offset,limit};
}
function publicRecord({structure_signature,similarity_fingerprint,...r}) {return r;}
const order=(a,b)=>a.report_id.localeCompare(b.report_id)||a.molecule_id.localeCompare(b.molecule_id);
const popcount=Uint8Array.from({length:256},(_,n)=>{let count=0;for(;n;n&=n-1)count++;return count;});
export function tanimoto(a,b) {
  const x=Buffer.from(a,'base64'),y=Buffer.from(b,'base64');let intersection=0,union=0;
  check(x.length===256&&y.length===256,'Invalid molecular fingerprint length');
  for(let i=0;i<x.length;i++){intersection+=popcount[x[i]&y[i]];union+=popcount[x[i]|y[i]];}
  return union?intersection/union:1;
}
export async function listMolecules(library,args={}) {
  const {offset,limit}=paging(args);
  if(args.export_path!==undefined) {
    check(typeof args.export_path==='string'&&path.isAbsolute(args.export_path),'export_path must be an absolute path to a new JSON file');
    check(args.offset===undefined&&args.limit===undefined,'Export includes the full scope; omit offset and limit');
  }
  const indexed=await indexedRecords(library,args), records=indexed.records.sort(order).map(publicRecord);
  const incomplete=withUnavailable(indexed.unavailable_reports);
  if(args.export_path!==undefined) {
    await fs.writeFile(args.export_path,JSON.stringify({method:MOLECULE_METHOD,total:records.length,records,...incomplete}),{flag:'wx',mode:0o600});
    return {export_path:args.export_path,total:records.length,method:MOLECULE_METHOD,...incomplete};
  }
  return {records:records.slice(offset,offset+limit),total:records.length,offset,limit,next_offset:offset+limit<records.length?offset+limit:null,method:MOLECULE_METHOD,...incomplete};
}
export async function searchMolecules(library,args) {
  const {query,mode,min_similarity=0}=args,{offset,limit}=paging(args);
  check(['exact','similarity'].includes(mode),'mode must be exact or similarity');
  check(Number.isFinite(min_similarity)&&min_similarity>=0&&min_similarity<=1,'min_similarity must be between 0 and 1');
  check(mode==='similarity'||args.min_similarity===undefined,'min_similarity is only valid for similarity searches');
  check(query && typeof query==='object' && !Array.isArray(query),'Supply a structure or report/molecule query');
  let source;
  if(Object.hasOwn(query,'smiles')) {
    check(Object.keys(query).length===1 && typeof query.smiles==='string'&&query.smiles.trim()&&query.smiles.length<=100000,'Supply only a nonempty smiles query (at most 100000 characters)');
    const [r]=await calculateStructures([query.smiles]);
    check(!r.error&&ready(r),r.error??'Invalid molecular query',{code:'invalid_structure_query'});source=r;
  } else {
    check(Object.keys(query).length===2 && typeof query.report_id==='string'&&typeof query.molecule_id==='string','Supply query.smiles OR query.report_id and query.molecule_id');
    const {records}=await indexedRecords(library,{report_id:query.report_id});source=records.find(r=>r.molecule_id===query.molecule_id);
    check(source,'Unknown query molecule; use list_molecules with report_id to find molecule IDs');
  }
  const {records,unavailable_reports}=await indexedRecords(library,{folder:args.folder});
  const matches=mode==='exact'?records.filter(r=>r.canonical_structure===source.canonical_structure):records.map(r=>({...r,score:tanimoto(source.similarity_fingerprint,r.similarity_fingerprint)})).filter(r=>r.score>=min_similarity);
  matches.sort((a,b)=>(mode==='similarity'?b.score-a.score:0)||order(a,b));
  return {records:matches.slice(offset,offset+limit).map(publicRecord),total:matches.length,total_reports:new Set(matches.map(r=>r.report_id)).size,
    offset,limit,next_offset:offset+limit<matches.length?offset+limit:null,mode,query_structure:source.canonical_structure,method:MOLECULE_METHOD,...withUnavailable(unavailable_reports)};
}
