import {readMetadata, writeMetadata} from './derived-metadata.mjs';
// Immutable evidence bytes. Reports own references; the store never touches source files.
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {importArrayFile} from './array-import.mjs';
import {arrayBlocks} from './array-blocks.mjs';
import {readMaskSummary} from './mask-summary.mjs';
const check=(ok,message)=>{if(!ok)throw new Error(message);};
export const blobPattern=/^sha256:[a-f0-9]{64}$/;
export const isBlobId=value=>typeof value==='string' && blobPattern.test(value);
export const isBlobRef=value=>value && typeof value==='object' && !Array.isArray(value) && isBlobId(value.blob);
const digest=b=>crypto.createHash('sha256').update(b).digest('hex');
const stamp=s=>`${s.ino}:${s.size}:${s.mtimeMs}:${s.ctimeMs}`;
export class ObjectStore {
  constructor(root,{maxCacheBytes=64*1024*1024}={}) {this.root=path.resolve(root);this.maxCacheBytes=maxCacheBytes;this.cache=new Map();this.cacheBytes=0;this.stats=new Map();this.verified=new Map();}
  filename(blob){check(isBlobId(blob),'Invalid stored-data reference');return path.join(this.root,blob.slice(7));}
  identity(blob){const file=this.filename(blob),s=fs.lstatSync(file);check(s.isFile()&&!s.isSymbolicLink(),'Stored data must be a regular file');check(fs.realpathSync(path.dirname(file))===fs.realpathSync(this.root),'Stored data outside object store');return stamp(s);}
  remember(key,value,bytes,identity){if(bytes>this.maxCacheBytes)return;const old=this.cache.get(key);if(old)this.cacheBytes-=old.bytes;this.cache.delete(key);this.cache.set(key,{value,bytes,identity});this.cacheBytes+=bytes;while(this.cacheBytes>this.maxCacheBytes){const first=this.cache.keys().next().value;this.cacheBytes-=this.cache.get(first).bytes;this.cache.delete(first);}}
  verify(blob){const identity=this.identity(blob);if(this.verified.get(blob)===identity)return identity;const h=crypto.createHash('sha256'),b=Buffer.allocUnsafe(65536),fd=fs.openSync(this.filename(blob),'r');try{let n;while((n=fs.readSync(fd,b,0,b.length,null)))h.update(b.subarray(0,n));}finally{fs.closeSync(fd);}check(h.digest('hex')===blob.slice(7),'Stored data checksum mismatch: '+blob);this.verified.set(blob,identity);if(this.verified.size>10000)this.verified.delete(this.verified.keys().next().value);return identity;}
  readBytesSync(ref){const blob=typeof ref==='string'?ref:ref.blob;const identity=this.identity(blob),cached=this.cache.get(blob);if(cached?.identity===identity){this.cache.delete(blob);this.cache.set(blob,cached);return cached.value;}const bytes=fs.readFileSync(this.filename(blob));check(digest(bytes)===blob.slice(7),'Stored data checksum mismatch: '+blob);this.remember(blob,bytes,bytes.length,identity);return bytes;}
  async readBytes(ref){return this.readBytesSync(ref);}
  // Hash and copy the same open file; never populate the interactive data cache.
  async copyTo(blob,destination,{signal,buffer}={}){
    const filename=this.filename(blob),before=await fsp.lstat(filename);
    check(before.isFile()&&!before.isSymbolicLink(),'Stored data must be a regular file');
    let input,output,owned,complete=false;
    try{
      signal?.throwIfAborted();
      input=await fsp.open(filename,fs.constants.O_RDONLY|(fs.constants.O_NOFOLLOW??0)|(fs.constants.O_NONBLOCK??0));
      const opened=await input.stat();
      check(opened.isFile()&&stamp(opened)===stamp(before),'Stored data changed before export');
      output=await fsp.open(destination,'wx',0o600);owned=await output.stat();
      // Export workers reuse one buffer across sequential files, never concurrently.
      buffer??=Buffer.allocUnsafe(Math.max(1,Math.min(opened.size,1024*1024)));
      check(Buffer.isBuffer(buffer)&&buffer.length>0&&buffer.length<=1024*1024,'Invalid copy buffer');
      const hash=crypto.createHash('sha256');
      let total=0;
      for(;;){
        signal?.throwIfAborted();
        const {bytesRead}=await input.read(buffer,0,buffer.length,null);
        if(!bytesRead)break;
        total+=bytesRead;check(total<=opened.size,'Stored data changed during export');
        hash.update(buffer.subarray(0,bytesRead));
        for(let offset=0;offset<bytesRead;){
          signal?.throwIfAborted();
          const {bytesWritten}=await output.write(buffer,offset,bytesRead-offset,null);
          check(bytesWritten>0,'Incomplete export write');offset+=bytesWritten;
        }
      }
      check(total===opened.size&&stamp(await input.stat())===stamp(opened),'Stored data changed during export');
      check(hash.digest('hex')===blob.slice(7),'Stored data checksum mismatch: '+blob);
      signal?.throwIfAborted();
      const destinationStat=await fsp.lstat(destination);
      check(destinationStat.dev===owned.dev&&destinationStat.ino===owned.ino,'Export destination changed during copy');
      await output.close();output=undefined;
      await input.close();input=undefined;
      complete=true;
    }finally{
      try{await Promise.all([input?.close(),output?.close()]);}
      finally{if(owned&&!complete){
        const current=await fsp.lstat(destination).catch(e=>{if(e.code!=='ENOENT')throw e;});
        if(current?.dev===owned.dev&&current?.ino===owned.ino)await fsp.rm(destination,{force:true});
      }}
    }
  }
  async publish(filename,bytes){await fsp.mkdir(this.root,{recursive:true,mode:0o700});const temp=path.join(this.root,'.import-'+crypto.randomUUID());try{await fsp.writeFile(temp,bytes,{flag:'wx',mode:0o600});try{await fsp.link(temp,filename);}catch(e){if(e.code!=='EEXIST')throw e;}}finally{await fsp.rm(temp,{force:true});}}
  async putBytes(bytes){const blob='sha256:'+digest(bytes);await this.publish(this.filename(blob),bytes);const saved=this.readBytesSync({blob});check(saved.equals(bytes),'Stored data collision');return {blob};}
  validateRef(ref){check(isBlobRef(ref),'Expected stored array reference');check(['float64-le','float32-le'].includes(ref.dtype),'Invalid array dtype');check(Number.isSafeInteger(ref.length)&&ref.length>0,'Invalid array length');check(ref.nulls===undefined||isBlobId(ref.nulls),'Invalid null mask reference');return ref.dtype==='float64-le'?8:4;}
  arrayStats(bytes,dtype){const width=dtype==='float64-le'?8:4;check(bytes.length>0&&bytes.length%width===0,'Invalid array byte length');let lo=Infinity,hi=-Infinity,previous,sign=0,monotonic=true;for(let i=0;i<bytes.length;i+=width){const v=width===8?bytes.readDoubleLE(i):bytes.readFloatLE(i);check(Number.isFinite(v),'Arrays require finite numbers');lo=Math.min(lo,v);hi=Math.max(hi,v);if(i){const next=Math.sign(v-previous);if(!next||(sign&&sign!==next))monotonic=false;sign=next;}previous=v;}return {length:bytes.length/width,bounds:[lo,hi],monotonic:bytes.length>width&&monotonic};}
  async putArray(input,base,field,{gaps=false,cache,retainDecoded=false}={}){
    if(isBlobRef(input)){const stats=await this.describeArray(input);check(gaps||!stats.hasNulls,field+': null gaps only allowed in trace y');return {...input};}
    if(!Array.isArray(input))return importArrayFile(this,input,base,field,{gaps,cache,retainDecoded});
    let bytes,dtype='float64-le',mask;
    if(Array.isArray(input)){check(input.length>0,field+': empty array');bytes=Buffer.allocUnsafe(input.length*8);for(let i=0;i<input.length;i++){const v=input[i];check(Number.isFinite(v)||(gaps&&v===null),field+': expected finite numbers'+(gaps?' or null gaps':''));if(v===null){mask??=Buffer.alloc(Math.ceil(input.length/8));mask[i>>3]|=1<<(i&7);}bytes.writeDoubleLE(v??0,i*8);}}

    check(gaps||!mask?.some(v=>v!==0),field+': null gaps only allowed in trace y');
    const stats=this.arrayStats(bytes,dtype),ref={...await this.putBytes(bytes),dtype,length:stats.length};
    if(mask){check(mask.length===Math.ceil(stats.length/8),'Invalid null mask length');ref.nulls=(await this.putBytes(mask)).blob;}
    await this.writeStats(ref,stats);await this.describeArray(ref);return ref;
  }
  async writeStats(ref,stats){
    await writeMetadata(this.filename(ref.blob)+'.'+ref.dtype+'.json', {version:1,blob:ref.blob,dtype:ref.dtype,...stats,identity:this.identity(ref.blob)});
  }
  async describeArray(ref){
    const width=this.validateRef(ref),identity=this.identity(ref.blob);
    check(fs.statSync(this.filename(ref.blob)).size===ref.length*width,'Stored array length mismatch');
    const key=ref.blob+':'+ref.dtype,entry=this.stats.get(key);
    const validBounds=b=>Array.isArray(b)&&b.length===2&&b.every(Number.isFinite)&&b[0]<=b[1];
    let stats=entry?.identity===identity ? entry.stats : null;
    if(!stats){
      stats=await readMetadata(this.filename(ref.blob)+'.'+ref.dtype+'.json',b=>b.version===1&&b.blob===ref.blob&&b.dtype===ref.dtype&&b.length===ref.length&&validBounds(b.bounds)&&typeof b.monotonic==='boolean');
      if(stats){if(stats.identity!==identity)this.verify(ref.blob);}
      else {stats=scannedStats(this,{...ref,nulls:undefined});await this.writeStats(ref,stats);}
      this.stats.set(key,{identity,stats});
      if(this.stats.size>10000)this.stats.delete(this.stats.keys().next().value);
    }
    check(stats.length===ref.length,'Stored array length mismatch');
    let bounds=stats.bounds,hasNulls=false;
    if(ref.nulls){
      const mask=await readMaskSummary(this,ref.nulls);
      check(mask.length===Math.ceil(ref.length/8),'Invalid null mask length');
      if(ref.length%8)check((mask.lastByte>>(ref.length%8))===0,'Invalid null mask padding');
      hasNulls=mask.hasNulls;
      if(hasNulls){
        const maskIdentity=this.identity(ref.nulls),filename=this.filename(ref.blob)+'.'+ref.dtype+'.'+ref.nulls.slice(7)+'.json';
        let masked=await readMetadata(filename,b=>b.version===1&&b.blob===ref.blob&&b.nulls===ref.nulls&&b.dtype===ref.dtype&&b.length===ref.length&&validBounds(b.bounds));
        if(masked){if(masked.identity!==identity||masked.maskIdentity!==maskIdentity){this.verify(ref.blob);this.verify(ref.nulls);}}
        else {
          const {bounds:[lo,hi]}=scannedStats(this,ref);
          check(Number.isFinite(lo),'Array contains no finite values');
          masked={version:1,blob:ref.blob,nulls:ref.nulls,dtype:ref.dtype,length:ref.length,bounds:[lo,hi],identity,maskIdentity};
          await writeMetadata(filename,masked);
        }
        bounds=masked.bounds;
      }
    }
    return {length:ref.length,bounds,monotonic:stats.monotonic&&!hasNulls,hasNulls};
  }
  readArray(ref){const width=this.validateRef(ref),key='array:'+ref.blob+':'+ref.dtype+':'+ref.length+':'+(ref.nulls??''),identity=this.identity(ref.blob)+':'+(ref.nulls?this.identity(ref.nulls):'');const cached=this.cache.get(key);if(cached?.identity===identity){this.cache.delete(key);this.cache.set(key,cached);return cached.value;}const bytes=this.readBytesSync(ref),mask=ref.nulls?this.readBytesSync({blob:ref.nulls}):null;check(bytes.length===ref.length*width,'Stored array length mismatch');if(mask){check(mask.length===Math.ceil(ref.length/8),'Invalid null mask length');if(ref.length%8)check((mask.at(-1)>>(ref.length%8))===0,'Invalid null mask padding');}const result=new Array(ref.length);for(let i=0;i<result.length;i++)result[i]=mask&&(mask[i>>3]&(1<<(i&7)))?null:width===8?bytes.readDoubleLE(i*width):bytes.readFloatLE(i*width);this.remember(key,result,ref.length*8,identity);return result;}
  async arrayChunk(ref,offset,count){
    const width=this.validateRef(ref);check(Number.isSafeInteger(offset)&&offset>=0&&offset<ref.length&&Number.isSafeInteger(count)&&count>0&&count<=65536,'Invalid array chunk');
    this.verify(ref.blob);check(fs.statSync(this.filename(ref.blob)).size===ref.length*width,'Stored array length mismatch');
    const mask=ref.nulls?this.readBytesSync({blob:ref.nulls}):null;
    if(mask){check(mask.length===Math.ceil(ref.length/8),'Invalid null mask length');if(ref.length%8)check((mask.at(-1)>>(ref.length%8))===0,'Invalid null mask padding');}
    const n=Math.min(count,ref.length-offset),bytes=Buffer.allocUnsafe(n*width),fd=fs.openSync(this.filename(ref.blob),'r');
    try{let read=0;while(read<bytes.length){const got=fs.readSync(fd,bytes,read,bytes.length-read,offset*width+read);check(got>0,'Incomplete stored array');read+=got;}}finally{fs.closeSync(fd);}
    const out=Buffer.allocUnsafe(n*8);for(let i=0;i<n;i++){const j=offset+i;out.writeDoubleLE(mask&&(mask[j>>3]&(1<<(j&7)))?NaN:width===8?bytes.readDoubleLE(i*width):bytes.readFloatLE(i*width),i*8);}return out;
  }
  clear(){this.cache.clear();this.cacheBytes=0;this.stats.clear();this.verified.clear();}
}

// Missing derived metadata must not make a cold thumbnail load whole arrays.
function scannedStats(store,ref){
  let lo=Infinity,hi=-Infinity,previous,sign=0,monotonic=true,length=0;
  for(const {values} of arrayBlocks(store,ref))for(const value of values){
    length++;if(!Number.isFinite(value)){monotonic=false;continue;}
    lo=Math.min(lo,value);hi=Math.max(hi,value);
    if(previous!==undefined){const next=Math.sign(value-previous);if(!next||(sign&&sign!==next))monotonic=false;sign=next;}
    previous=value;
  }
  return {length,bounds:[lo,hi],monotonic:length>1&&monotonic};
}
