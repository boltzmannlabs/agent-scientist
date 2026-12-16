// Shared portable-array reader for standalone packages and managed imports.
import fs from 'node:fs/promises';
import {readRegularFile} from './file-input.mjs';
import path from 'node:path';
import crypto from 'node:crypto';
const check=(ok,message)=>{if(!ok)throw new Error(message);};
async function readFile(descriptor,base,field){
  check(descriptor&&typeof descriptor.file==='string',field+': expected file reference');
  const filename=await fs.realpath(path.resolve(base,descriptor.file)),relative=path.relative(base,filename);
  check(relative&&relative!=='..'&&!relative.startsWith('..'+path.sep)&&!path.isAbsolute(relative),field+': array file must stay inside package directory');
  const bytes=await readRegularFile(filename,{field});
  if(descriptor.sha256!==undefined){
    check(typeof descriptor.sha256==='string'&&/^[a-f0-9]{64}$/.test(descriptor.sha256),field+': invalid checksum');
    check(crypto.createHash('sha256').update(bytes).digest('hex')===descriptor.sha256,field+': checksum mismatch');
  }
  return bytes;
}
export async function readArrayFile(input,base,field){
  check(input&&typeof input.file==='string',field+': expected numerical array or file reference');
  check(['float64-le','float32-le'].includes(input.dtype),field+': dtype must be float64-le or float32-le');
  check(Number.isSafeInteger(input.length)&&input.length>0,field+': positive array length required');
  base=await fs.realpath(base);
  const bytes=await readFile(input,base,field),width=input.dtype==='float64-le'?8:4;
  check(bytes.length===input.length*width,field+': byte length does not match descriptor');
  let mask;
  if(input.nulls!==undefined){
    check(input.nulls&&typeof input.nulls==='object'&&!Array.isArray(input.nulls)&&Object.keys(input.nulls).every(key=>key==='file'||key==='sha256'),field+': invalid null mask descriptor');
    mask=await readFile(input.nulls,base,field+' null mask');
    check(mask.length===Math.ceil(input.length/8),field+': invalid null mask length');
    if(input.length%8)check((mask.at(-1)>>(input.length%8))===0,field+': invalid null mask padding');
  }
  return {bytes,dtype:input.dtype,mask};
}
