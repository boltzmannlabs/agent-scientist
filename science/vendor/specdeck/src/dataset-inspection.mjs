// Exact retained-data reads. Never populate the viewer cache or transform samples.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {setImmediate as yieldTurn} from 'node:timers/promises';
import {arrayBlocks} from './array-blocks.mjs';

export const INLINE_SAMPLES = 2000;
export const INLINE_BYTES = 128 * 1024;
const fail = (code, message, recovery) => {
  throw Object.assign(new Error(message), {code, ...(recovery ? {recovery} : {})});
};
const tooLarge = () => fail('dataset_too_large', 'Dataset selection exceeds the inline response limit.',
  'Set output_dir to a new absolute directory for numerical files, or request narrower bounds.');
const within = (v, bounds) => !bounds || (v >= bounds[0] && v <= bounds[1]);

// Yield between bounded scans so long selections do not monopolise MCP/UI work.
async function* blocks(store, ref) {
  for (const block of arrayBlocks(store, ref)) {await yieldTurn(); yield block;}
}
function validate(dataset, store, bounds) {
  if (!['trace','grid'].includes(dataset.kind))
    fail('dataset_kind_unsupported', 'inspect_dataset supports traces and grids.', 'Use inspect_table for table values.');
  if (!bounds || typeof bounds !== 'object' || Array.isArray(bounds) ||
      Object.entries(bounds).some(([axis, pair]) => !['x','y'].includes(axis) ||
        !Array.isArray(pair) || pair.length !== 2 || !pair.every(Number.isFinite) || pair[0] > pair[1]) ||
      (dataset.kind === 'trace' && bounds.y !== undefined))
    fail('invalid_selection', 'Use increasing finite x bounds for traces, or x/y bounds for grids.');
  for (const ref of Object.values(dataset.data)) store.validateRef(ref);
  const {x,y,z} = dataset.data;
  if (x.nulls || (dataset.kind === 'grid' && (y.nulls || z.nulls)) ||
      (dataset.kind === 'trace' ? x.length !== y.length : !Number.isSafeInteger(x.length*y.length) || z.length !== x.length*y.length))
    fail('invalid_report', 'Invalid stored dataset dimensions or missing-value mask.');
}
async function selectAxis(store, ref, bounds) {
  if (!bounds) return {start:0, end:ref.length, count:ref.length};
  let start=ref.length, end=0, count=0;
  for await (const block of blocks(store,ref)) for (let i=0;i<block.values.length;i++)
    if (within(block.values[i],bounds)) {start=Math.min(start,block.offset+i);end=block.offset+i+1;count++;}
  return {start,end,count};
}
async function plan(dataset,store,bounds,inline) {
  const {x,y} = dataset.data;
  if (dataset.kind === 'trace') {
    let count=x.length;
    if (bounds.x) {
      count=0;
      for await (const block of blocks(store,x)) {
        for (const v of block.values) if (within(v,bounds.x)) count++;
        if (inline && count>INLINE_SAMPLES) tooLarge();
      }
    }
    return {count, original:[x.length], shape:[count]};
  }
  const xs=await selectAxis(store,x,bounds.x), ys=await selectAxis(store,y,bounds.y);
  if ((xs.count && xs.count!==xs.end-xs.start) || (ys.count && ys.count!==ys.end-ys.start))
    fail('invalid_report', 'Grid coordinate selection is not contiguous.');
  return {count:xs.count*ys.count,original:[y.length,x.length],shape:[ys.count,xs.count],xs,ys};
}
async function writeAll(handle, bytes) {
  for (let offset=0;offset<bytes.length;) {
    const {bytesWritten}=await handle.write(bytes,offset,bytes.length-offset,null);
    if (!bytesWritten) throw Error('Incomplete dataset output write');
    offset+=bytesWritten;
  }
}

// Only remove files created by this request, and never a replaced directory/file.
async function outputDirectory(directory) {
  if (!path.isAbsolute(directory)) throw Error('output_dir must be absolute');
  try {await fs.mkdir(directory,{mode:0o700});}
  catch (error) {
    if (error.code !== 'EEXIST') throw error;
    throw Object.assign(new Error('The output directory already exists.', {cause:error}), {
      code:'output_exists', path:directory,
      recovery:'Choose a new directory; existing files were not changed.',
    });
  }
  const owner=await fs.lstat(directory), files=[];
  const same = (a,b) => a?.dev===b?.dev && a?.ino===b?.ino;
  const stat = file => fs.lstat(file).catch(e=>{if(e.code!=='ENOENT')throw e;});
  const check = async () => {if(!same(owner,await stat(directory)))throw Error('Dataset output directory changed');};
  return {
    directory, check,
    async create(name) {
      await check();const filename=path.join(directory,name),handle=await fs.open(filename,'wx',0o600);
      files.push({filename,handle,owner:await handle.stat()});return handle;
    },
    async copy(store,blob,name) {
      await check();const filename=path.join(directory,name);
      await store.copyTo(blob,filename);
      files.push({filename,owner:await fs.lstat(filename)});await check();
    },
    async close() {await Promise.all(files.map(f=>f.handle?.close()));},
    async cleanup() {
      if (!same(owner,await stat(directory))) return;
      for (const f of files) if(same(f.owner,await stat(f.filename)))await fs.unlink(f.filename);
      await fs.rmdir(directory).catch(e=>{if(!['ENOENT','ENOTEMPTY','EEXIST'].includes(e.code))throw e;});
    },
  };
}

async function sink(ref, axis, output) {
  const width=ref.dtype==='float64-le'?8:4, values=[], hash=crypto.createHash('sha256');
  const file=output?await output.create(axis+'.bin'):null;
  const mask=output&&ref.nulls?await output.create(axis+'.nulls'):null;
  const maskHash=mask?crypto.createHash('sha256'):null;
  const bytes=output?Buffer.allocUnsafe(65536*width):null;
  const masks=mask?Buffer.allocUnsafe(8193):null;
  let length=0, bit=0, byte=0;
  return {
    async add(block, keep) {
      let used=0, maskUsed=0;
      for(let i=0;i<block.values.length;i++) if(keep(i,block.offset+i)) {
        length++;
        if (!output) {values.push(Number.isNaN(block.values[i])?null:block.values[i]);continue;}
        block.bytes.copy(bytes,used,i*width,(i+1)*width);used+=width;
        if(mask) {
          if(block.missing[i>>3]&(1<<(i&7)))byte|=1<<bit;
          if(++bit===8){masks[maskUsed++]=byte;bit=0;byte=0;}
        }
      }
      if(used){const part=bytes.subarray(0,used);hash.update(part);await writeAll(file,part);}
      if(maskUsed){const part=masks.subarray(0,maskUsed);maskHash.update(part);await writeAll(mask,part);}
    },
    async finish() {
      if(!output)return values;
      if(mask&&bit){const last=Buffer.from([byte]);maskHash.update(last);await writeAll(mask,last);}
      const descriptor={file:axis+'.bin',dtype:ref.dtype,length,sha256:hash.digest('hex')};
      if(mask)descriptor.nulls={file:axis+'.nulls',sha256:maskHash.digest('hex')};
      return descriptor;
    },
  };
}
async function copyArray(store,ref,axis,output) {
  const width=store.validateRef(ref);
  if((await fs.stat(store.filename(ref.blob))).size!==ref.length*width ||
    (ref.nulls&&(await fs.stat(store.filename(ref.nulls))).size!==Math.ceil(ref.length/8)))
    fail('invalid_report','Stored array or mask length mismatch');
  await output.copy(store,ref.blob,axis+'.bin');
  const descriptor={file:axis+'.bin',dtype:ref.dtype,length:ref.length,sha256:ref.blob.slice(7)};
  if(ref.nulls){await output.copy(store,ref.nulls,axis+'.nulls');descriptor.nulls={file:axis+'.nulls',sha256:ref.nulls.slice(7)};}
  return descriptor;
}
async function readSelected(dataset,store,bounds,selection,output) {
  const data={}, sinks={};
  for(const [axis,ref] of Object.entries(dataset.data)) sinks[axis]=await sink(ref,axis,output);
  if(dataset.kind==='trace') {
    const ys=blocks(store,dataset.data.y);
    try {
      for await(const x of blocks(store,dataset.data.x)) {
        const {value:y,done}=await ys.next();
        if(done||y.offset!==x.offset||y.values.length!==x.values.length)throw Error('Stored trace length mismatch');
        const keep=i=>within(x.values[i],bounds.x);
        await sinks.x.add(x,keep);await sinks.y.add(y,keep);
      }
      if(!(await ys.next()).done)throw Error('Stored trace length mismatch');
    } finally {await ys.return();}
  } else {
    const {xs,ys}=selection, nx=dataset.data.x.length;
    for(const axis of ['x','y','z']) {
      const keep=axis==='x'?(_,i)=>i>=xs.start&&i<xs.end:axis==='y'?(_,i)=>i>=ys.start&&i<ys.end:
        (_,i)=>i%nx>=xs.start&&i%nx<xs.end&&Math.floor(i/nx)>=ys.start&&Math.floor(i/nx)<ys.end;
      for await(const block of blocks(store,dataset.data[axis])) await sinks[axis].add(block,keep);
    }
  }
  for(const [axis,s] of Object.entries(sinks))data[axis]=await s.finish();
  return data;
}

export async function inspectDataset(dataset,store,{report_id,revision},{bounds={},output_dir}={}) {
  validate(dataset,store,bounds);
  if(output_dir!==undefined&&(typeof output_dir!=='string'||!path.isAbsolute(output_dir)))throw Error('output_dir must be absolute');
  const selection=await plan(dataset,store,bounds,output_dir===undefined);
  if(!selection.count)fail('empty_selection','No samples fall within the requested bounds.');
  if(output_dir===undefined&&selection.count>INLINE_SAMPLES)tooLarge();
  const complete=selection.count===(dataset.kind==='trace'?dataset.data.x.length:dataset.data.z.length);
  const result={report_id,revision,dataset_id:dataset.id,kind:dataset.kind,axes:dataset.axes,source_ids:dataset.source_ids??[],
    selection:{bounds,original_shape:selection.original,returned_shape:selection.shape,complete},source_arrays:dataset.data};
  if(Buffer.byteLength(JSON.stringify({result}))>INLINE_BYTES)
    fail('dataset_metadata_too_large','Dataset metadata exceeds the response limit.');
  if(output_dir===undefined) {
    // Bound the intermediate payload; MCP also checks its complete response.
    result.data=await readSelected(dataset,store,bounds,selection,null);
    if(Buffer.byteLength(JSON.stringify({result}))>INLINE_BYTES)tooLarge();
    return result;
  }
  const output=await outputDirectory(output_dir);let success=false;
  try {
    let data={};
    if(complete)for(const [axis,ref]of Object.entries(dataset.data))data[axis]=await copyArray(store,ref,axis,output);
    else data=await readSelected(dataset,store,bounds,selection,output);
    // Publish the manifest last; failed requests never expose a usable manifest.
    await output.check();
    const manifest=await output.create('dataset.json');
    await manifest.writeFile(JSON.stringify({...result,data}));
    await output.close();await output.check();success=true;
    return {...result,output_dir,manifest_path:path.join(output_dir,'dataset.json')};
  } finally {
    if(!success){await output.close();await output.cleanup();}
  }
}
