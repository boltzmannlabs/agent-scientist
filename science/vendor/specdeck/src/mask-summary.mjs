import {readMetadata, writeMetadata} from './derived-metadata.mjs';
// Derived mask metadata lets admission validate gaps without loading a full mask.
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import {withRegularFile} from './file-input.mjs';
function remember(store,blob,identity,value){store.stats.set('mask:'+blob,{identity,value});if(store.stats.size>10000)store.stats.delete(store.stats.keys().next().value);return value;}
export async function writeMaskSummary(store,blob,value){
  const identity=store.identity(blob),body={version:1,blob,...value,identity};
  await writeMetadata(store.filename(blob)+'.mask.json',body);
  return remember(store,blob,identity,body);
}
export async function readMaskSummary(store,blob){
  const identity=store.identity(blob),entry=store.stats.get('mask:'+blob);if(entry?.identity===identity)return entry.value;
  const file=store.filename(blob),size=(await fs.stat(file)).size;
  const saved=await readMetadata(file+'.mask.json',b=>b.version===1&&b.blob===blob&&b.length===size&&typeof b.hasNulls==='boolean'&&Number.isInteger(b.lastByte)&&b.lastByte>=0&&b.lastByte<=255);
  if(saved){
    if(saved.identity!==identity)store.verify(blob);
    return remember(store,blob,identity,saved);
  }
  const value=await withRegularFile(await fs.realpath(file),{field:'Stored mask'},async handle=>{
    const hash=crypto.createHash('sha256'),buffer=Buffer.allocUnsafe(Math.max(1,Math.min(size,1024*1024)));let length=0,hasNulls=false,lastByte=0;
    for(;;){const {bytesRead}=await handle.read(buffer,0,buffer.length,null);if(!bytesRead)break;const bytes=buffer.subarray(0,bytesRead);hash.update(bytes);length+=bytesRead;hasNulls ||= bytes.some(v=>v!==0);lastByte=bytes[bytesRead-1];}
    if(hash.digest('hex')!==blob.slice(7))throw new Error('Stored data checksum mismatch: '+blob);
    return {length,hasNulls,lastByte};
  });
  return writeMaskSummary(store,blob,value);
}
