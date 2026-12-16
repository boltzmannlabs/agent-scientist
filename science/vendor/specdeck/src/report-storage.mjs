import {readOrganization} from './organization.mjs';
import {checkReportMetadata} from './report-compatibility.mjs';
// Portable export and conservative garbage collection of immutable evidence.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {isBlobRef,isBlobId} from './blob-store.mjs';
import {requireDirectory,readRegularFile} from './file-input.mjs';
export function referencedBlobs(doc){const refs=new Set();for(const d of doc.datasets??[])for(const value of Object.values(d.data??{}))if(isBlobRef(value)){refs.add(value.blob);if(value.nulls)refs.add(value.nulls);}for(const a of doc.assets??[])if(a.blob)refs.add(a.blob);return refs;}

export function checkedReportBlobs(doc) {
  checkReportMetadata(doc);
  const invalid = () => {throw Object.assign(new Error('Invalid stored-data reference structure; operation stopped.'), {code:'invalid_report'});};
  const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
  if (!Array.isArray(doc.datasets ?? []) || !Array.isArray(doc.assets ?? [])) invalid();
  for (const dataset of doc.datasets ?? []) {
    if (!object(dataset) || !object(dataset.data)) invalid();
    if (dataset.kind === 'table') {
      if (!Array.isArray(dataset.data.rows) || Object.keys(dataset.data).some(key => key !== 'rows')) invalid();
      continue;
    }
    const axes = dataset.kind === 'trace' ? ['x','y'] : dataset.kind === 'grid' ? ['x','y','z'] : null;
    if (!axes || Object.keys(dataset.data).length !== axes.length) invalid();
    for (const axis of axes) {
      const ref = dataset.data[axis];
      if (Array.isArray(ref)) continue; // Inline arrays have no shared objects.
      if (!object(ref)) invalid();
      if (Object.hasOwn(ref,'blob')) {
        if (!isBlobId(ref.blob) || !['float64-le','float32-le'].includes(ref.dtype) || !Number.isSafeInteger(ref.length) || ref.length <= 0 ||
            Object.keys(ref).some(key => !['blob','dtype','length','nulls'].includes(key)) ||
            (ref.nulls !== undefined && (!isBlobId(ref.nulls) || dataset.kind !== 'trace' || axis !== 'y'))) invalid();
      } else if (typeof ref.file !== 'string' || !ref.file || Object.keys(ref).some(key => !['file','dtype','length','sha256','nulls'].includes(key)) ||
          (ref.nulls !== undefined && (!object(ref.nulls) || typeof ref.nulls.file !== 'string' || Object.keys(ref.nulls).some(key => !['file','sha256'].includes(key))))) invalid();
    }
  }
  for (const asset of doc.assets ?? []) {
    if (!object(asset)) invalid();
    if (Object.hasOwn(asset,'blob')) {if (!isBlobId(asset.blob)) invalid();}
    else if (typeof asset.file !== 'string' && typeof asset.data !== 'string') invalid();
  }
  return referencedBlobs(doc);
}

// Created under the library lock before copying; GC treats live exports as owners.
const pinPattern=/^\.export-pin-[a-f0-9-]+\.json$/;
export async function pinExport(root,doc){
  const file=path.join(root,'.export-pin-'+crypto.randomUUID()+'.json'),temporary=file+'.tmp';
  try{
    await fs.writeFile(temporary,JSON.stringify({version:1,pid:process.pid,blobs:[...referencedBlobs(doc)]}),{flag:'wx',mode:0o600});
    await fs.rename(temporary,file);
  }finally{await fs.rm(temporary,{force:true});}
  // Unique path belongs to this operation. Removal after all copying has stopped
  // can race GC safely: GC either keeps these objects one more cycle or skips it.
  return ()=>fs.rm(file,{force:true});
}
async function pinnedBlobs(root){
  const live=new Set();
  for(const name of await fs.readdir(root))if(pinPattern.test(name)){
    const file=path.join(root,name);let pin;
    try{pin=JSON.parse(await fs.readFile(file,'utf8'));}catch(e){if(e.code==='ENOENT')continue;throw e;}
    if(pin?.version!==1||!Number.isSafeInteger(pin.pid)||pin.pid<=0||!Array.isArray(pin.blobs)||!pin.blobs.every(b=>isBlobId(b)))throw new Error('Invalid export protection: '+file);
    try{process.kill(pin.pid,0);}catch(e){if(e.code==='ESRCH'){await fs.rm(file,{force:true});continue;}if(e.code!=='EPERM')throw e;}
    for(const blob of pin.blobs)live.add(blob.slice(7));
  }
  return live;
}
async function writeJSON(filename,value){
  const file=await fs.open(filename,'wx',0o600);let pending='';
  const emit=async text=>{pending+=text;if(pending.length>=65536){await file.writeFile(pending);pending='';}};
  async function write(value){
    if(Array.isArray(value)){await emit('[');for(let i=0;i<value.length;i++){if(i)await emit(',');await write(value[i]);}await emit(']');return;}
    if(value&&typeof value==='object'){await emit('{');let first=true;for(const [key,item]of Object.entries(value)){if(item===undefined)continue;if(!first)await emit(',');first=false;await emit(JSON.stringify(key)+':');await write(item);}await emit('}');return;}
    await emit(JSON.stringify(value)??'null');
  }
  try{await write(value);if(pending)await file.writeFile(pending);await file.sync();}finally{await file.close();}
}
// The caller captures and validates the manifest before pinning its objects.
export async function exportStoredReport(pkg,store,output){
  if(!path.isAbsolute(output))throw new Error('output_dir must be absolute');
  await fs.mkdir(output,{mode:0o700}); // Must be new; never modify an existing export.
  const owned=await fs.lstat(output);
  const stillOwned=async()=>{const current=await fs.lstat(output).catch(e=>{if(e.code!=='ENOENT')throw e;});return current?.dev===owned.dev&&current?.ino===owned.ino;};
  try{
    await fs.mkdir(path.join(output,'data'));
    const written=new Set(),controller=new AbortController();
    const copy=async (blob,buffer)=>{if(!isBlobId(blob))throw new Error('Invalid stored-data reference');const relative='data/'+blob.slice(7);if(!written.has(blob)){await store.copyTo(blob,path.join(output,relative),{signal:controller.signal,buffer});written.add(blob);}return relative;};
    // A small fixed queue avoids serial metadata latency for reports with many
    // tiny objects. Drain every worker before cleanup; never leave copies running.
    const blobs=[...referencedBlobs(pkg.doc)];let next=0,failure;
    await Promise.all(Array.from({length:Math.min(4,blobs.length)},async()=>{
      const buffer=Buffer.allocUnsafe(1024*1024);
      while(!controller.signal.aborted&&next<blobs.length){
        const blob=blobs[next++];
        try{await copy(blob,buffer);}catch(error){failure??=error;controller.abort(error);}
      }
    }));
    if(failure)throw failure;
    const doc={...pkg.doc,datasets:[],...(pkg.doc.assets?{assets:[]}: {})};
    for(const dataset of pkg.doc.datasets??[]){
      if(dataset.kind==='table'){doc.datasets.push(dataset);continue;}
      const data={};
      for(const [axis,ref] of Object.entries(dataset.data)){
        if(!isBlobRef(ref)){data[axis]=ref;continue;}
        data[axis]={file:await copy(ref.blob),dtype:ref.dtype,length:ref.length,sha256:ref.blob.slice(7)};
        if(ref.nulls)data[axis].nulls={file:await copy(ref.nulls),sha256:ref.nulls.slice(7)};
      }
      doc.datasets.push({...dataset,data});
    }
    for(const asset of pkg.doc.assets??[]){if(!asset.blob){doc.assets.push(asset);continue;}const {blob,mime_type,width,height,sha256,...metadata}=asset;doc.assets.push({...metadata,file:await copy(blob)});}
    const filename=path.join(output,'report.json'),temporary=path.join(output,'.report.json.tmp');await writeJSON(temporary,doc);if(!await stillOwned())throw new Error('Export directory changed during export');await fs.rename(temporary,filename);return filename;
  }catch(e){if(await stillOwned())await fs.rm(output,{recursive:true,force:true});throw e;}
}
// A batch is committed by organization.json only after every directory is staged.
// Recover under the library lock: restore an interrupted batch, or finish its purge.
export async function recoverPendingDeletions(root){
  root=await fs.realpath(root);
  const names=(await fs.readdir(root)).filter(name=>/^\.deleting-[a-f0-9]{24}-[a-f0-9-]+$/.test(name));
  if(!names.length)return;
  const organization=await readOrganization(root,{required:true});
  // Validate every staged manifest before restoring or purging any directory.
  for(const name of names){
    const directory=path.join(root,name);
    await requireDirectory(directory);
    checkedReportBlobs(JSON.parse(await readRegularFile(path.join(directory,'current.json'),{encoding:'utf8'})));
  }
  for(const name of names){
    const id=name.slice(10,34),staged=path.join(root,name);
    if(organization.reports[id]?.deleted_at){
      const destination=path.join(root,id);
      try{await fs.lstat(destination);throw new Error('Interrupted deletion conflicts with an existing report: '+id);}catch(error){if(error.code!=='ENOENT')throw error;}
      await fs.rename(staged,destination);
    }else await fs.rm(staged,{recursive:true,force:true});
  }
}
export async function collectUnusedObjects(root,store,{graceMs=3600000}={}){
  if(!Number.isFinite(graceMs)||graceMs<0)throw new Error('Invalid cleanup grace period');
  root=await fs.realpath(root);
  await readOrganization(root);
  // Validate the store before deleting anything, including export pins.
  const objectDirectory=await requireDirectory(store.root,{allowMissing:true});
  const live=await pinnedBlobs(root);
  // Fail closed on unreadable manifests. Trash is intentionally included.
  for(const name of await fs.readdir(root))if(/^[a-f0-9]{24}$/.test(name)){
    const directory=path.join(root,name);await requireDirectory(directory);
    const doc=JSON.parse(await readRegularFile(path.join(directory,'current.json'),{encoding:'utf8'}));
    for(const blob of checkedReportBlobs(doc))live.add(blob.slice(7));
  }
  let removed=0,bytes=0;const cutoff=Date.now()-graceMs;
  const entries=objectDirectory?await fs.readdir(store.root):[];
  for(const name of entries){const hash=name.slice(0,64);if(live.has(hash)||!(/^[a-f0-9]{64}(?:\.[a-zA-Z0-9.-]+\.json)?$/.test(name)||/^\.import-[a-f0-9-]+$/.test(name)))continue;const file=path.join(store.root,name),stat=await fs.lstat(file);if(!stat.isFile()||stat.mtimeMs>cutoff)continue;await fs.unlink(file);if(/^[a-f0-9]{64}$/.test(name))removed++;bytes+=stat.size;}
  for(const name of await fs.readdir(root))if(/^(?:\.deleted-[a-f0-9]{24}-|\.import-report-)[a-f0-9-]+$/.test(name)){const file=path.join(root,name),stat=await fs.lstat(file);if(stat.isDirectory()&&stat.mtimeMs<=cutoff)await fs.rm(file,{recursive:true,force:true});}
  if(removed)store.clear();return {removed,bytes};
}
