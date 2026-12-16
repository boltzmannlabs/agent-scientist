// Bounded file-backed ingestion. Numerical and mask bytes never pass through JSON
// or a full JavaScript array; publish only after both inputs pass validation.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {withRegularFile} from './file-input.mjs';
import {writeMaskSummary} from './mask-summary.mjs';
const check=(ok,message)=>{if(!ok)throw new Error(message);};
const hash=()=>crypto.createHash('sha256');
const chunkBytes=4*1024*1024;
const identity=s=>[s.dev,s.ino,s.size,s.mtimeMs,s.ctimeMs].join(':');
async function source(descriptor,base,field){
  check(descriptor&&typeof descriptor.file==='string',field+': expected file reference');
  if(descriptor.sha256!==undefined)check(typeof descriptor.sha256==='string'&&/^[a-f0-9]{64}$/.test(descriptor.sha256),field+': invalid checksum');
  const file=await fs.realpath(path.resolve(base,descriptor.file)),relative=path.relative(base,file);
  check(relative&&relative!=='..'&&!relative.startsWith('..'+path.sep)&&!path.isAbsolute(relative),field+': array file must stay inside package directory');
  return file;
}
async function readExactly(handle,buffer,length){
  for(let offset=0;offset<length;){const {bytesRead}=await handle.read(buffer,offset,length-offset,null);check(bytesRead>0,'Incomplete array file');offset+=bytesRead;}
}
async function publish(store,temp,digest){
  const blob='sha256:'+digest,file=store.filename(blob);
  try{await fs.link(temp,file);}catch(e){if(e.code!=='EEXIST')throw e;}
  // Verify written bytes and preexisting deduplicated objects with bounded memory.
  store.identity(blob);
  await withRegularFile(await fs.realpath(file),{field:'Stored data'},async handle=>{
    const checksum=hash(),buffer=Buffer.allocUnsafe(chunkBytes);
    for(;;){const {bytesRead}=await handle.read(buffer,0,buffer.length,null);if(!bytesRead)break;checksum.update(buffer.subarray(0,bytesRead));}
    check(checksum.digest('hex')===digest,'Stored data checksum mismatch: '+blob);
  });
  return blob;
}
export async function importArrayFile(store,input,base,field,{gaps=false,cache,retainDecoded=false}={}){
  check(input&&typeof input.file==='string',field+': expected numerical array or file reference');
  check(['float32-le','float64-le'].includes(input.dtype),field+': dtype must be float64-le or float32-le');
  check(Number.isSafeInteger(input.length)&&input.length>0,field+': positive array length required');
  const width=input.dtype==='float32-le'?4:8,size=input.length*width;
  check(Number.isSafeInteger(size),field+': array byte length is too large');
  base=await fs.realpath(base);const file=await source(input,base,field);
  let maskFile;
  if(input.nulls!==undefined){
    check(input.nulls&&typeof input.nulls==='object'&&!Array.isArray(input.nulls)&&Object.keys(input.nulls).every(k=>k==='file'||k==='sha256'),field+': invalid null mask descriptor');
    maskFile=await source(input.nulls,base,field+' null mask');
  }
  const key=JSON.stringify([file,input.dtype,input.length,input.sha256,maskFile,input.nulls?.sha256]),cached=cache?.get(key);
  if(cached){
    const unchanged=await withRegularFile(file,{field},async(_,stat)=>{
      if(identity(stat)!==cached.sourceIdentity)return false;
      return !maskFile||withRegularFile(maskFile,{field:field+' null mask'},(_,stat)=>identity(stat)===cached.maskIdentity);
    });
    if(unchanged&&store.identity(cached.ref.blob)===cached.storedIdentity&&(!cached.ref.nulls||store.identity(cached.ref.nulls)===cached.storedMaskIdentity)){
      check(gaps||!cached.hasNulls,field+': null gaps only allowed in trace y');return {...cached.ref};
    }
  }
  let sourceIdentity,maskIdentity;
  const decoded=retainDecoded&&input.length*8<=store.maxCacheBytes?new Array(input.length):null;
  await fs.mkdir(store.root,{recursive:true,mode:0o700});
  const temporary=path.join(store.root,'.import-'+crypto.randomUUID()),maskTemp=maskFile?path.join(store.root,'.import-'+crypto.randomUUID()):null;
  let output,maskOutput,result;
  try{
    output=await fs.open(temporary,'wx',0o600);if(maskTemp)maskOutput=await fs.open(maskTemp,'wx',0o600);
    result=await withRegularFile(file,{field},async (handle,stat)=>{
      sourceIdentity=identity(stat);
      check(stat.size===size,field+': byte length does not match descriptor');
      async function scan(maskHandle,maskStat){
        if(maskHandle)maskIdentity=identity(maskStat);
        if(maskHandle)check(maskStat.size===Math.ceil(input.length/8),field+': invalid null mask length');
        const buffer=Buffer.allocUnsafe(Math.min(chunkBytes,size)),maskBuffer=maskHandle?Buffer.allocUnsafe(Math.ceil(buffer.length/width/8)):null,checksum=hash(),maskChecksum=maskHandle?hash():null;
        let lo=Infinity,hi=-Infinity,visibleLo=Infinity,visibleHi=-Infinity,previous,sign=0,monotonic=true,hasNulls=false,lastMaskByte=0;
        for(let offset=0;offset<size;offset+=buffer.length){
          const count=Math.min(buffer.length,size-offset),samples=count/width,maskCount=Math.ceil(samples/8);
          await readExactly(handle,buffer,count);
          if(maskHandle){await readExactly(maskHandle,maskBuffer,maskCount);lastMaskByte=maskBuffer[maskCount-1];maskChecksum.update(maskBuffer.subarray(0,maskCount));await maskOutput.writeFile(maskBuffer.subarray(0,maskCount));
            if(offset+count===size&&input.length%8)check((maskBuffer[maskCount-1]>>(input.length%8))===0,field+': invalid null mask padding');}
          for(let i=0;i<samples;i++){
            const value=width===4?buffer.readFloatLE(i*width):buffer.readDoubleLE(i*width);
            check(Number.isFinite(value),'Arrays require finite numbers');lo=Math.min(lo,value);hi=Math.max(hi,value);
            if(offset||i){const next=Math.sign(value-previous);if(!next||(sign&&sign!==next))monotonic=false;sign=next;}previous=value;
            let missing=false;
            if(maskBuffer){missing=!!(maskBuffer[i>>3]&(1<<(i&7)));hasNulls ||= missing;
              if(!missing){visibleLo=Math.min(visibleLo,value);visibleHi=Math.max(visibleHi,value);}}
            if(decoded)decoded[offset/width+i]=missing?null:value;
          }
          checksum.update(buffer.subarray(0,count));await output.writeFile(buffer.subarray(0,count));
        }
        if(!maskBuffer){visibleLo=lo;visibleHi=hi;}
        check(gaps||!hasNulls,field+': null gaps only allowed in trace y');check(Number.isFinite(visibleLo),'Array contains no finite values');
        const digest=checksum.digest('hex'),maskDigest=maskChecksum?.digest('hex');
        check(input.sha256===undefined||input.sha256===digest,field+': checksum mismatch');
        check(input.nulls?.sha256===undefined||input.nulls.sha256===maskDigest,field+' null mask: checksum mismatch');
        return {digest,maskDigest,stats:{length:input.length,bounds:[lo,hi],monotonic:input.length>1&&monotonic},hasNulls,lastMaskByte,bounds:[visibleLo,visibleHi]};
      }
      return maskFile?withRegularFile(maskFile,{field:field+' null mask'},scan):scan();
    });
    await output.close();output=undefined;if(maskOutput){await maskOutput.close();maskOutput=undefined;}
    const ref={blob:await publish(store,temporary,result.digest),dtype:input.dtype,length:input.length};
    if(maskTemp)ref.nulls=await publish(store,maskTemp,result.maskDigest);
    // Removing the staging hard links changes ctime: do it before recording
    // the final identities, otherwise the next read needlessly rehashes the data.
    await fs.rm(temporary,{force:true});if(maskTemp)await fs.rm(maskTemp,{force:true});
    await store.writeStats(ref,result.stats);
    if(ref.nulls)await writeMaskSummary(store,ref.nulls,{length:Math.ceil(ref.length/8),hasNulls:result.hasNulls,lastByte:result.lastMaskByte});
    if(result.hasNulls){
      const body={blob:ref.blob,nulls:ref.nulls,dtype:ref.dtype,length:ref.length,bounds:result.bounds,identity:store.identity(ref.blob),maskIdentity:store.identity(ref.nulls)};
      await store.publish(store.filename(ref.blob)+'.'+ref.dtype+'.'+ref.nulls.slice(7)+'.json',Buffer.from(JSON.stringify({body,checksum:hash().update(JSON.stringify(body)).digest('hex')})));
    }
    if(decoded)store.remember('array:'+ref.blob+':'+ref.dtype+':'+ref.length+':'+(ref.nulls??''),decoded,ref.length*8,store.identity(ref.blob)+':'+(ref.nulls?store.identity(ref.nulls):''));
    cache?.set(key,{ref:{...ref},sourceIdentity,maskIdentity,hasNulls:result.hasNulls,storedIdentity:store.identity(ref.blob),storedMaskIdentity:ref.nulls?store.identity(ref.nulls):undefined});
    return ref;
  }finally{
    try{await Promise.all([output?.close(),maskOutput?.close()]);}
    finally{await Promise.all([fs.rm(temporary,{force:true}),...(maskTemp?[fs.rm(maskTemp,{force:true})]:[])]);}
  }
}
