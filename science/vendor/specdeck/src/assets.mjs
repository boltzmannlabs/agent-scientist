import {quotedID, recordIDsError} from './id-diagnostics.mjs';
import {reportAsset} from './report-schema-bundle.mjs';
import {readRegularFile} from './file-input.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
const check=(ok,message)=>{if(!ok)throw new Error(message);};

// Shared by image views and scheme items. Once observations refer to an image,
// its ID identifies evidence bytes, not a replaceable presentation thumbnail.
export function checkAssetIdentity(before, after) {
  const anchored = new Set([...(before.doc.annotations ?? []), ...(after.doc.annotations ?? [])]
    .map(annotation => annotation.anchor.asset_id).filter(Boolean));
  const replacements = new Map(after.assets.map(asset => [asset.id, asset]));
  for (const asset of before.assets) {
    const replacement = replacements.get(asset.id);
    check(!replacement || !anchored.has(asset.id) || replacement.sha256 === asset.sha256,
      'An annotated image cannot change under the same asset_id; add a new asset and re-anchor its observations');
  }
}

function assetDetails(asset, base) {
  const details = asset.details === undefined ? undefined : structuredClone(asset.details);
  if (!asset.file) return details;
  const original = {path:path.resolve(base,asset.file)};
  if (details === undefined) return {provenance:original};
  // Explicit scalar/array metadata is retained exactly. Add generated provenance
  // only where it fits without replacing or reinterpreting authored metadata.
  if (details && typeof details === 'object' && !Array.isArray(details)) {
    if (details.provenance === undefined) details.provenance = original;
    else if (details.provenance && typeof details.provenance === 'object' && !Array.isArray(details.provenance) && details.provenance.path === undefined) details.provenance.path = original.path;
  }
  return details;
}
export function assetMetadata(asset){return Object.fromEntries(Object.keys(asset).filter(key=>key!=='data').map(key=>[key,asset[key]]));}
function storedAsset(metadata,store){const result={...metadata};Object.defineProperty(result,'data',{enumerable:true,get:()=>store.readBytesSync(result).toString('base64')});return result;}
const tags=new Set(['svg','g','defs','path','rect','circle','ellipse','line','polyline','polygon','text','tspan','linearGradient','radialGradient','stop','clipPath']);
const attrs=new Set(['xmlns','version','width','height','viewBox','preserveAspectRatio','id','d','x','y','x1','y1','x2','y2','cx','cy','r','rx','ry','points','transform','fill','fill-opacity','fill-rule','stroke','stroke-width','stroke-opacity','stroke-linecap','stroke-linejoin','stroke-dasharray','stroke-dashoffset','opacity','font-family','font-size','font-weight','font-style','text-anchor','dominant-baseline','dx','dy','offset','stop-color','stop-opacity','gradientUnits','gradientTransform','clip-path','clipPathUnits']);
const escape=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
const decode=s=>s.replace(/&(#x[\da-f]+|#\d+|amp|lt|gt|quot|apos);/gi,(_,v)=>v[0]==='#'?String.fromCodePoint(v[1].toLowerCase()==='x'?parseInt(v.slice(2),16):Number(v.slice(1))):({amp:'&',lt:'<',gt:'>',quot:'"',apos:"'"}[v]));
// Parse and reconstruct a deliberately small inert SVG subset. Unknown elements,
// CSS, URLs and XML declarations with entities fail instead of being executed.
export function staticSVG(input){
  check(!/<!DOCTYPE|<!ENTITY|<!\[CDATA/i.test(input),'SVG entities and document types are unsupported');
  const source=input.replace(/<\?xml[^?]*\?>/g,'').replace(/<!--[\s\S]*?-->/g,'').trim();
  const stack=[];let output='',offset=0,root=false,width,height;
  for(const match of source.matchAll(/<[^>]*>|[^<]+/g)){
    check(match.index===offset,'Malformed SVG');offset+=match[0].length;const token=match[0];
    if(!token.startsWith('<')){check(stack.length||!token.trim(),'SVG text outside root');output+=escape(decode(token));continue;}
    const close=token.match(/^<\/([\w]+)\s*>$/);
    if(close){check(stack.pop()===close[1],'Mismatched SVG tags');output+=`</${close[1]}>`;continue;}
    const open=token.match(/^<([\w]+)([\s\S]*?)(\/?)>$/);check(open&&tags.has(open[1]),'Unsupported SVG element');
    const [,tag,raw,self]=open;check(stack.length||tag==='svg'&&!root,'SVG must have one root');
    if(!stack.length)root=true;
    const values={}, re=/\s+([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g;let end=0;
    for(const a of raw.matchAll(re)){
      check(a.index===end,'Malformed SVG attribute');end=a.index+a[0].length;const name=a[1],value=decode(a[2]??a[3]);
      if(name==='style'){
        for(const rule of value.split(';').filter(s=>s.trim())){const p=rule.indexOf(':');check(p>0,'Invalid SVG style');const k=rule.slice(0,p).trim(),v=rule.slice(p+1).trim();check(attrs.has(k)&&!['id','xmlns'].includes(k),'Unsupported SVG style');values[k]=v;}
      }else {check(attrs.has(name),'Unsupported SVG attribute '+name);check(values[name]===undefined,'Duplicate SVG attribute');values[name]=value;}
    }
    check(!raw.slice(end).trim(),'Malformed SVG attributes');
    for(const [name,value] of Object.entries(values)){
      check(!/[\\\u0000-\u001f]/.test(value),'Invalid SVG attribute characters');
      if(/url\s*\(/i.test(value))check(/^url\(#[A-Za-z_][\w.-]*\)$/.test(value),'SVG URLs must be local fragment references');
      check(!/javascript:|data:|https?:|\/\//i.test(value)||name==='xmlns'&&value==='http://www.w3.org/2000/svg','External SVG resources unsupported');
    }
    if(tag==='svg'&&stack.length===0){
      const vb=values.viewBox?.trim().split(/[ ,]+/).map(Number);
      width=vb?.[2]??parseFloat(values.width);height=vb?.[3]??parseFloat(values.height);
      check(Number.isFinite(width)&&width>0&&Number.isFinite(height)&&height>0,'SVG requires positive viewBox or dimensions');values.xmlns='http://www.w3.org/2000/svg';
    }
    output+=`<${tag}${Object.entries(values).map(([k,v])=>` ${k}="${escape(v)}"`).join('')}${self?'/':''}>`;
    if(!self)stack.push(tag);
  }
  check(root&&!stack.length&&offset===source.length,'Incomplete SVG');return {text:output,width,height};
}
function validDimensions(mime,width,height){return [width,height].every(n=>Number.isFinite(n)&&n>0&&n<=20000&&(mime==='image/svg+xml'||Number.isInteger(n)));}
export async function resolveAssets(records=[],base=process.cwd(),store,{packageRoot}={}){
  check(Array.isArray(records)&&records.length<=100,'assets must contain at most 100 records');
  for (const asset of records) reportAsset.parse(asset);let total=0;
  const idError=recordIDsError(records.map(a=>a.id), 'assets');check(!idError,idError);
  for(const a of records){
    check([a.file,a.data,a.blob].filter(v=>typeof v==='string').length===1,'Asset needs file, retained base64 data OR a stored reference');
  }
  // Package paths have less authority than explicitly selected authoring paths.
  // Resolve every file boundary before any image content is read or retained.
  const root=packageRoot===undefined?null:await fs.realpath(packageRoot);
  const files=await Promise.all(records.map(async a=>{
    if(!a.file)return null;
    const filename=await fs.realpath(path.resolve(base,a.file));
    if(root!==null){
      const relative=path.relative(root,filename);
      check(relative&&relative!=='..'&&!relative.startsWith('..'+path.sep)&&!path.isAbsolute(relative),
        'Image "'+a.id+'" points outside the report package. Copy the image into the package folder and update its file reference.');
    }
    return filename;
  }));
  return Promise.all(records.map(async (a,index)=>{
    let bytes;
    if(a.blob&&store){
      try{
        const file=store.filename(a.blob)+'.image.json';const saved=JSON.parse(await fs.readFile(file,'utf8'));
        check(crypto.createHash('sha256').update(JSON.stringify(saved.body)).digest('hex')===saved.checksum,'Stored image metadata checksum mismatch');
        const meta=saved.body;check(meta.blob===a.blob&&['image/png','image/webp','image/svg+xml'].includes(meta.mime_type)&&validDimensions(meta.mime_type,meta.width,meta.height)&&meta.sha256===a.blob.slice(7),'Invalid stored image metadata');
        if(meta.identity!==store.identity(a.blob))store.verify(a.blob);
        total+=meta.bytes;check(meta.bytes>0&&meta.bytes<=8*1024*1024&&total<=32*1024*1024,'Assets exceed size limit');
        return storedAsset({id:a.id,blob:a.blob,mime_type:meta.mime_type,width:meta.width,height:meta.height,sha256:meta.sha256,...(a.context!==undefined?{context:a.context}:{}),...(assetDetails(a,base)!==undefined?{details:assetDetails(a,base)}:{})},store);
      }catch(e){if(e.code!=='ENOENT')throw e;}
    }
    if(a.blob){check(store,'Stored images require their report library');bytes=await store.readBytes(a);}
    else if(a.file){bytes=await readRegularFile(files[index],{field:'Asset',maxBytes:8*1024*1024});}
    else {check(a.data.length<=12*1024*1024&&/^[A-Za-z0-9+/]*={0,2}$/.test(a.data),'Invalid asset data');bytes=Buffer.from(a.data,'base64');}
    total+=bytes.length;check(bytes.length<=8*1024*1024&&total<=32*1024*1024,'Assets exceed size limit');
    check(bytes.length>0, 'Asset ' + quotedID(a.id) + ': image data is empty');
    let mime_type,width,height;
    if(bytes.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10]))){check(bytes.length>=33,'Invalid PNG');mime_type='image/png';width=bytes.readUInt32BE(16);height=bytes.readUInt32BE(20);}
    else if(bytes.toString('ascii',0,4)==='RIFF'&&bytes.toString('ascii',8,12)==='WEBP'){
      const format=bytes.toString('ascii',12,16);mime_type='image/webp';
      if(format==='VP8X'&&bytes.length>=30){width=1+bytes.readUIntLE(24,3);height=1+bytes.readUIntLE(27,3);}
      else if(format==='VP8L'&&bytes.length>=25&&bytes[20]===0x2f){const bits=bytes.readUInt32LE(21);width=(bits&0x3fff)+1;height=((bits>>>14)&0x3fff)+1;}
      else if(format==='VP8 '&&bytes.length>=30){check(bytes.subarray(23,26).equals(Buffer.from([157,1,42])),'Invalid WebP');width=bytes.readUInt16LE(26)&0x3fff;height=bytes.readUInt16LE(28)&0x3fff;}
      else throw new Error('Unsupported WebP encoding');
    } else {
      const text=bytes.toString('utf8');
      // Preserve SVG declarations/comments and the sanitizer's security diagnostics.
      const prefix=text.replace(/<\?xml[^?]*\?>/g,'').replace(/<!--[\s\S]*?-->/g,'').trimStart();
      const svgLike=/^<svg(?:[\s/>]|$)/.test(prefix) || /<!DOCTYPE|<!ENTITY|<!\[CDATA/i.test(text);
      check(svgLike, 'Asset ' + quotedID(a.id) + ': unrecognised image format; expected PNG, WebP or SVG');
      const svg=staticSVG(text);bytes=Buffer.from(svg.text);mime_type='image/svg+xml';({width,height}=svg);
    }
    check(validDimensions(mime_type,width,height),'Invalid or excessive asset dimensions');
    const metadata={id:a.id,mime_type,width,height,sha256:crypto.createHash('sha256').update(bytes).digest('hex'),
      ...(a.context!==undefined?{context:a.context}:{}),...(assetDetails(a,base)!==undefined?{details:assetDetails(a,base)}:{})};
    if(!store)return {...metadata,data:bytes.toString('base64')};
    const {blob}=await store.putBytes(bytes),body={blob,mime_type,width,height,sha256:metadata.sha256,bytes:bytes.length,identity:store.identity(blob)};
    await store.publish(store.filename(blob)+'.image.json',Buffer.from(JSON.stringify({body,checksum:crypto.createHash('sha256').update(JSON.stringify(body)).digest('hex')})));
    return storedAsset({...metadata,blob},store);
  }));
}
