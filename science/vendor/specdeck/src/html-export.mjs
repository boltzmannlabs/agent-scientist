// Self-contained viewing exports. Live library/MCP and shared viewer stay unchanged.
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {thumbnailSpec} from './report-thumbnail.mjs';
import {renderExportHeader,exportHeaderStyle} from './html-header.mjs';
import {randomUUID} from 'node:crypto';
import {loadPackage,summary} from './package.mjs';
import {encodeArray,pack,HTML_FORMAT,COMPACT_SETTINGS} from './html-codec.mjs';
const escapeHTML=text=>String(text).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

export function createHTMLPayload(pkg,{quality='compact',view_id,revision=pkg.revision,report_id}={}) {
  if(!['compact','lossless'].includes(quality))throw Error('quality must be compact or lossless');
  if(view_id&&!pkg.views.some(v=>v.id===view_id))throw Error('Unknown view: '+view_id);
  const state={...summary(pkg),revision,version:revision,...(report_id?{report_id}:{})};
  const refs=Object.create(null),tables=Object.create(null),blocks=[],seen=new Map(),arrays=[];
  for(const [id,dataset]of pkg.datasets) {
    if(dataset.kind==='table'){tables[id]=dataset.data.rows;continue;}
    refs[id]=Object.create(null);
    for(const [axis,values]of Object.entries(dataset.data)) {
      const intensity=dataset.kind==='grid'?axis==='z':axis==='y';
      const {key,block,stats}=encodeArray(values,{compact:quality==='compact'&&intensity,grid:dataset.kind==='grid'});
      if(!seen.has(key)){seen.set(key,blocks.length);blocks.push(block);}
      refs[id][axis]=seen.get(key);arrays.push({dataset_id:id,axis,...stats});
    }
  }
  const metadata=JSON.stringify({state,tables});
  if(Buffer.byteLength(metadata)>256*1024*1024)throw Error('Metadata exceeds the HTML viewer limit');
  return {format:HTML_FORMAT,quality,...(view_id?{view_id}:{}),
    state:pack(metadata),refs,blocks,
    manifest:{revision,quality,...(quality==='compact'?{settings:COMPACT_SETTINGS}:{}),arrays}};
}

export async function renderHTML(pkg,options={}) {
  const payload=createHTMLPayload(pkg,options);
  const [shell,code,license]=await Promise.all([
    fs.readFile(new URL('../web/browser.html',import.meta.url),'utf8'),
    fs.readFile(new URL('../web/offline.mjs',import.meta.url)),
    fs.readFile(new URL('../LICENSE',import.meta.url),'utf8'),
  ]);
  const {banner,dialog}=renderExportHeader(pkg.doc,payload.quality,options.collection);
  // Only base64 and JSON-escaped metadata enter scripts. No report text is executable.
  const boot=`try{const b=Uint8Array.from(atob('${pack(code)}'),c=>c.charCodeAt(0));const code=await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).text();const s=document.createElement('script');s.type='module';s.textContent=code;document.body.appendChild(s);}catch(e){const n=document.getElementById('errorBanner');n.hidden=false;n.textContent='Could not open this report. Use a current browser with gzip decompression support. '+e.message;}`;
  const scripts=`<script id="specdeck-snapshot" type="application/json">${JSON.stringify(payload).replaceAll('<','\\u003c')}</script><script type="module">${boot}</script>`;
  const marker='<script type="module" src="browser.mjs"></script>';
  if(!shell.includes(marker))throw Error('Rebuild the packaged HTML viewer');
  const html=shell.replace(marker,()=>scripts)
    .replace('<title>SpecDeck</title>',()=>`<title>${escapeHTML(pkg.doc.title)} · SpecDeck</title>`)
    .replace('<meta charset="utf-8" />',`<meta charset="utf-8" /><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'" />`)
    .replace('</head>',()=>exportHeaderStyle+'</head>')
    .replace('<main class="specdeck-workspace">',()=>banner+'<main class="specdeck-workspace">')
    .replace('</body>',()=>dialog+'</body>');
  return {html:html.replace('<!doctype html>',()=> '<!doctype html>\n<!-- '+license.replaceAll('--','—')+' -->'),manifest:payload.manifest};
}

export async function exportHTML({package_path,report_id,library,output,quality='compact',view_id,expected_revision,collection=false}={}) {
  if(Boolean(package_path)===Boolean(report_id))throw Error('Provide exactly one package_path or report_id');
  if(!output||!path.isAbsolute(output)||path.extname(output).toLowerCase()!=='.html')throw Error('output must be a new absolute .html path');
  if(!['compact','lossless'].includes(quality))throw Error('quality must be compact or lossless');
  if(!report_id&&(library||expected_revision))throw Error('library and expected_revision require report_id');
  try{await fs.lstat(output);throw Error('Output already exists: '+output);}catch(error){if(error.code!=='ENOENT')throw error;}
  let scratch,owner,revision;
  try {
    if(report_id) {
      // Reuse the revision-pinned portable export; never modify the saved report.
      const {ReportLibrary}=await import('./report-library.mjs');
      owner=new ReportLibrary(library);
      clearTimeout(owner.cleanupTimer);
      scratch=await fs.mkdtemp(path.join(os.tmpdir(),'specdeck-html-'));
      const exported=await owner.export(report_id,path.join(scratch,'package'),expected_revision);
      package_path=exported.package_path;revision=exported.revision;
    }
    const pkg=await loadPackage(package_path);
    const card=collection?{title:pkg.doc.title,updated_at:pkg.doc.updated_at??null,counts:{sources:pkg.doc.sources?.length??0,observations:pkg.doc.annotations?.length??0,molecules:pkg.molecules.size},techniques:collectionTechniques(pkg.doc),thumbnail:thumbnailSpec(pkg).create()}:undefined;
    const {html,manifest}=await renderHTML(pkg,{quality,view_id,revision,report_id,collection});
    const temporary=path.join(path.dirname(output),'.specdeck-html-'+randomUUID());
    try {
      await fs.writeFile(temporary,html,{flag:'wx',mode:0o600});
      // link is atomic and refuses an existing destination, including symlinks.
      await fs.link(temporary,output);
    } finally {await fs.rm(temporary,{force:true});}
    const bytes=Buffer.byteLength(html);
    return {path:output,bytes,quality,revision:manifest.revision,...(card?{card}:{}),
      warnings:bytes>5_000_000?['HTML exceeds 5 MB. Large grids and embedded images may remain large even after compression.']:[]};
  } finally {
    if(owner)clearTimeout(owner.cleanupTimer);
    if(scratch)await fs.rm(scratch,{recursive:true,force:true});
  }
}

// Navigation hints from explicit dataset/source metadata, never inferred from a filename.
export function collectionTechniques(doc) {
  const found=new Set(),named=text=>{
    const value=String(text??'').normalize('NFKC');
    const nucleus=value.match(/^(1H|13C|19F|31P)(?:$|[^A-Za-z0-9])/);
    if(nucleus)found.add({'1H':'¹H','13C':'¹³C','19F':'¹⁹F','31P':'³¹P'}[nucleus[1]]);
    for(const [pattern,label] of [[/\bIR\b|\binfrared\b/i,'IR'],[/\b(?:HRMS|MS)\b/i,'MS'],[/\bUV[– -]?vis\b/i,'UV–vis']])if(pattern.test(value))found.add(label);
    for(const name of ['COSY','HSQC','HMBC','NOESY','ROESY','TOCSY','DEPT'])if(new RegExp('\\b'+name+'[A-Z0-9]*\\b','i').test(value))found.add(name);
  };
  for(const source of doc.sources??[])named(source.details?.experiment??source.details?.technique);
  for(const data of doc.datasets??[]){
    named(data.label);
    for(const axis of Object.values(data.axes??{})){
      if(axis.quantity==='ir_wavenumber')found.add('IR');
      if(axis.quantity==='mass_to_charge')found.add('MS');
      if(axis.quantity==='nmr_chemical_shift'){
        const nucleus=String(axis.label??'').normalize('NFKC').match(/^(1H|13C|19F|31P)(?:$|[^A-Za-z0-9])/);
        if(nucleus)found.add({'1H':'¹H','13C':'¹³C','19F':'¹⁹F','31P':'³¹P'}[nucleus[1]]);
      }
    }
  }
  return [...found];
}
