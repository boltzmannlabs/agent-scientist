// Portable collection navigation. Reports retain the ordinary self-contained export.
import fs from 'node:fs/promises';
import path from 'node:path';
import {exportHTML} from './html-export.mjs';
import {renderExportHeader,exportHeaderStyle} from './html-header.mjs';
const escapeHTML=text=>String(text??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function keys(value,allowed,label) {
  if(!value||typeof value!=='object'||Array.isArray(value))throw Error(label+' must be an object');
  for(const key of Object.keys(value))if(!allowed.includes(key))throw Error(label+': unknown field '+key);
}
function validate(manifest) {
  keys(manifest,['title','reports'],'Collection');
  if(manifest.title!==undefined&&(typeof manifest.title!=='string'||!manifest.title.trim()))throw Error('Collection title must be a nonempty string');
  if(!Array.isArray(manifest.reports)||!manifest.reports.length)throw Error('Collection reports must be a nonempty array');
  for(const [i,entry] of manifest.reports.entries()){
    keys(entry,['package_path','report_id','view_id','expected_revision'],'Report '+(i+1));
    for(const [key,value] of Object.entries(entry))if(typeof value!=='string'||!value.trim())throw Error('Report '+(i+1)+': '+key+' must be a nonempty string');
    if(Boolean(entry.package_path)===Boolean(entry.report_id))throw Error('Report '+(i+1)+': provide exactly one package_path or report_id');
    if(entry.package_path&&!path.isAbsolute(entry.package_path))throw Error('Collection package_path must be absolute');
    if(entry.expected_revision&&!entry.report_id)throw Error('expected_revision requires report_id');
  }
}

// These selectors exist only in the exported collection, never in the live library.
const collectionStyle = `
.collection-home#nativeHome{height:auto;min-height:0}
.collection-home .library-content{max-width:var(--export-content-width);padding:0 var(--export-gutter) 40px}
.collection-home .library-stats{box-sizing:border-box;min-height:42px;padding:8px 0;margin:0}
.collection-home .report-list{display:grid;grid-template-columns:minmax(0,1fr);gap:16px;margin-top:0;grid-auto-rows:1fr}
.collection-home .library-row{border:1px solid var(--border-strong);border-radius:10px;align-items:stretch;overflow:hidden}
.collection-home .library-open{flex-direction:column;align-items:stretch;gap:14px;padding:18px;text-decoration:none}
.collection-home .library-open:focus-visible{outline:2px solid var(--accent);outline-offset:-2px;border-radius:10px}
.collection-home .library-thumbnail{width:100%;height:140px;object-fit:contain}
.collection-home .library-row-text{width:100%;gap:8px}
.collection-home .library-row-title{white-space:normal;overflow-wrap:anywhere;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;height:42px;flex:none}
.collection-home .library-row-counts{min-height:36px;align-content:start}
.collection-home .collection-updated{flex-basis:100%}
.collection-home .collection-updated::before{content:none}
.collection-techniques{display:flex;flex-wrap:wrap;gap:5px;min-height:24px;align-content:start}
.collection-technique{font-size:11px;line-height:20px;padding:0 7px;border:1px solid var(--border-strong);border-radius:5px;color:var(--muted);white-space:nowrap}
.collection-home .library-row-date{display:inline;font:inherit;color:inherit}
@media(min-width:700px){.collection-home .report-list{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(min-width:1000px){.collection-home .report-list{grid-template-columns:repeat(auto-fill,minmax(340px,1fr))}}
`;

async function renderIndex(title,reports,quality) {
  // Shared export banner; collection-only card styles layer over library typography.
  const [theme,styles,libraryStyle,shell,code,license]=await Promise.all([
    ...['theme.css','styles.css','native.css','report-library.html','offline-library.mjs'].map(name=>fs.readFile(new URL('../web/'+name,import.meta.url),'utf8')),
    fs.readFile(new URL('../LICENSE',import.meta.url),'utf8'),
  ]);
  const {banner,dialog}=renderExportHeader({title,summary:reports.length+' interactive reports. Open a report to explore its data and evidence; use the SpecDeck logo to return to this collection.'},quality);
  const totals={reports:reports.length,sources:0,observations:0,molecules:0};
  for(const {card} of reports)for(const key of ['sources','observations','molecules'])totals[key]+=card.counts[key];
  const stats=shell.match(/<div class="library-stats"[\s\S]*?<\/div>/)[0]
    .replace(/<span data-stat-count="(\w+)"><\/span>/g,(_,key)=>'<span data-stat-count="'+key+'">'+totals[key].toLocaleString('en-GB')+' '+(totals[key]===1?key.slice(0,-1):key)+'</span>');
  const previews={};
  const rows=reports.map(({file,card},i)=>{
    if(card.thumbnail?.svg)previews[i]=card.thumbnail.svg;
    const thumbnail=card.thumbnail?.svg?'<img class="library-thumbnail" alt="" aria-hidden="true" data-preview="'+i+'" src="data:image/svg+xml;base64,'+Buffer.from(card.thumbnail.svg).toString('base64')+'">':'<span class="library-thumbnail" aria-hidden="true"></span>';
    const counts=Object.entries(card.counts).map(([key,n])=>'<span>'+n.toLocaleString('en-GB')+' '+(n===1?key.slice(0,-1):key)+'</span>').join('');
    const contents='<span class="collection-techniques">'+card.techniques.map(v=>'<span class="collection-technique">'+escapeHTML(v)+'</span>').join('')+'</span>';
    const date=card.updated_at?'<span class="collection-updated"><time class="library-row-date" datetime="'+escapeHTML(card.updated_at)+'">Updated '+escapeHTML(card.updated_at.slice(0,10))+'</time></span>':'';
    return '<div class="library-row"><a class="library-open" title="'+escapeHTML(card.title)+'" href="'+file+'">'+thumbnail+'<span class="library-row-text"><span class="library-row-title">'+escapeHTML(card.title)+'</span><span class="library-row-counts">'+counts+date+'</span>'+contents+'</span></a></div>';

  }).join('');

  return '<!doctype html>\n<!-- '+license.replaceAll('--','—')+' -->\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:; connect-src \'none\'; object-src \'none\'; base-uri \'none\'; form-action \'none\'"><title>'+escapeHTML(title)+' · SpecDeck</title><style>'+theme+'\n'+styles+'\n'+libraryStyle+'</style>'+exportHeaderStyle+'<style>'+collectionStyle+'</style>'+'</head><body><div class="app-shell">'+banner+'<section id="nativeHome" class="collection-home" aria-label="Report library"><div class="library-content">'+stats+'<div id="reportList" class="report-list">'+rows+'</div></div></section></div>'+dialog+'<script id="collection-previews" type="application/json">'+JSON.stringify(previews).replaceAll('<','\\u003c')+'</script><script type="module">'+code.replaceAll('</script','<\\/script')+'</script></body></html>';
}

export async function exportHTMLCollection({manifest,output,quality='compact',library}={}) {
  validate(manifest);
  if(!['compact','lossless'].includes(quality))throw Error('quality must be compact or lossless');
  if(!output||!path.isAbsolute(output))throw Error('output must be a new absolute directory path');
  // Exclusive directory creation: never merge with or replace an existing collection.
  await fs.mkdir(output,{mode:0o700});
  const written=[],reports=[];
  try {
    for(const [i,entry] of manifest.reports.entries()){
      const file='report-'+String(i+1).padStart(3,'0')+'.html';
      const result=await exportHTML({...entry,...(entry.report_id&&library?{library}:{}),output:path.join(output,file),quality,collection:true});
      written.push(result.path);reports.push({...result,file});
    }
    const title=manifest.title??'Report collection',index=path.join(output,'SpecDeck-library.html');
    const html=await renderIndex(title,reports,quality);
    await fs.writeFile(index,html,{flag:'wx',mode:0o600});written.push(index);
    return {path:output,index,quality,bytes:Buffer.byteLength(html)+reports.reduce((sum,r)=>sum+r.bytes,0),reports:reports.map(({file,bytes,revision,warnings,card})=>({file,title:card.title,bytes,revision,warnings}))};
  } catch(error) {
    // Remove only files this operation wrote; never recursively delete user files.
    for(const file of written)await fs.unlink(file).catch(()=>{});
    await fs.rmdir(output).catch(()=>{});
    throw error;
  }
}
