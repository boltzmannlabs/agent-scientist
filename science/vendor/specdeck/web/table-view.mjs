import {tableCellSelected, canonicalTableAreas, tableMarkerLocation} from './table-model.mjs';
import {annotationAppearance} from './geometry.mjs';
// Native table content inside the existing plot frame. Text is never interpreted as HTML.
export function createTableView({parent,onSelection,onObservations,collecting}) {
 const frame=document.createElement('div');frame.className='table-view';frame.hidden=true;frame.setAttribute('aria-label','Table values');parent.append(frame);
 let dataset=null,observations=[],selected=null,selections=[],visible=true,table,body,drag=null,pivot=null,hovered=null,focused=null;
 const cellObservations=new Map();
 const node=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
 const anchor=areas=>({kind:'table',dataset_id:dataset.id,areas:canonicalTableAreas(areas)});
 function range(a,b){return {row_ids:dataset.data.rows.slice(Math.min(a.r,b.r),Math.max(a.r,b.r)+1).map(r=>r.id),column_ids:dataset.columns.slice(Math.min(a.c,b.c),Math.max(a.c,b.c)+1).map(c=>c.id)};}
 function emit(areas,add){onSelection(anchor(areas),add);}
 function selecting(e){return collecting()||e.shiftKey||e.metaKey||e.ctrlKey||e.altKey;}
 function activate(cell,e){
   const matches=cellObservations.get(cell)||[];
   if(selecting(e)||!matches.length)return false;
   const r=cell.dataset.r??(cell.scope==='row'?cell.parentElement.querySelector('[data-r]')?.dataset.r:undefined);
   const c=cell.dataset.c??(cell.scope==='col'?cell.cellIndex-1:undefined);
   onObservations(matches,anchor([{row_ids:r===undefined?'all':[dataset.data.rows[+r].id],column_ids:c===undefined?'all':[dataset.columns[+c].id]}]));return true;
 }
 function paint(){
   if(!dataset)return;
   const areas=drag?[range(drag.start,drag.end)]:selections.flatMap(s=>s.areas);
   const observation=observations.find(a=>a.id===(hovered??focused??selected));
   for(const cell of body.querySelectorAll('[data-cell]')){
     const row=dataset.data.rows[+cell.dataset.r].id,col=dataset.columns[+cell.dataset.c].id;
     const picked=tableCellSelected(areas,row,col);
     cell.classList.toggle('table-cell-selected',picked);cell.setAttribute('aria-selected',String(picked));
     cell.classList.toggle('table-cell-evidence',!!observation&&tableCellSelected(observation.anchor.areas,row,col));
   }
 }
 function renderMarkers(){
   table.querySelectorAll('.table-marker-group').forEach(n=>n.remove());
   for(const cell of cellObservations.keys()){cell.classList.remove('table-annotated');cell.removeAttribute('title');cell.removeAttribute('aria-label');const button=cell.querySelector('button');button?.removeAttribute('aria-label');button?.removeAttribute('title');cell.onpointerenter=cell.onpointerleave=cell.onfocusin=cell.onfocusout=null;}
   cellObservations.clear();
   hovered=null;focused=null;
   if(!visible)return;
   for(const observation of observations){
     const location=tableMarkerLocation(dataset,observation.anchor);if(!location)continue;
     const r=dataset.data.rows.findIndex(row=>row.id===location.row_id),c=dataset.columns.findIndex(col=>col.id===location.column_id);
     const cell=location.kind==='table'?table.tHead.rows[0].cells[0]
       :location.kind==='column'?table.tHead.rows[0].cells[c+1]
       :location.kind==='row'?body.querySelector('[data-r="'+r+'"]')?.parentElement.cells[0]
       :body.querySelector('[data-r="'+r+'"][data-c="'+c+'"]');
     if(!cell)continue;
     const matches=cellObservations.get(cell)||[];matches.push(observation);cellObservations.set(cell,matches);
   }
   for(const [cell,matches] of cellObservations){
     cell.classList.add('table-annotated');
     const label=cell.textContent+': '+matches.map(a=>(a.classification||'unclassified')+' — '+a.title).join('; ');
     cell.title=label;cell.setAttribute('aria-label',label);
     const button=cell.querySelector('button');if(button){button.setAttribute('aria-label',label);button.title=label;}
     const group=node('span');group.className='table-marker-group';group.setAttribute('aria-hidden','true');
     const colors=[...new Set(matches.map(a=>annotationAppearance(a.classification).color))];
     const tag=node('span');tag.className='table-corner-tag';
     tag.style.background=colors.length===1?colors[0]:'linear-gradient(135deg,'+colors.map((color,i)=>color+' '+i*100/colors.length+'% '+(i+1)*100/colors.length+'%').join(',')+')';group.append(tag);
     cell.append(group);
     cell.onpointerenter=()=>{hovered=matches.length===1?matches[0].id:null;paint();};cell.onpointerleave=()=>{hovered=null;paint();};
     cell.onfocusin=()=>{hovered=null;focused=matches.length===1?matches[0].id:null;paint();};cell.onfocusout=()=>{focused=null;paint();};
   }
 }
 function renderRows(){
   body.replaceChildren();
   for(let r=0;r<dataset.data.rows.length;r++){
     const row=dataset.data.rows[r],tr=node('tr'),head=node('th'),rowButton=node('button',row.id);head.scope='row';rowButton.title='Select row '+row.id;
     head.onclick=e=>{if(!activate(head,e))emit([{row_ids:[row.id],column_ids:'all'}],collecting()||e.metaKey||e.ctrlKey);};head.append(rowButton);tr.append(head);
     dataset.columns.forEach((column,c)=>{
       const cell=node('td');cell.dataset.cell='';cell.dataset.r=r;cell.dataset.c=c;cell.tabIndex=0;if(column.type==='text')cell.classList.add('table-text-cell');
       const v=row.values[column.id];cell.append(node('span',v===null?'—':String(v)));if(v===null)cell.setAttribute('aria-label',column.label+': missing');
       tr.append(cell);
     });body.append(tr);
   }
   if(!dataset.data.rows.length){const tr=node('tr'),td=node('td','No rows');td.colSpan=dataset.columns.length+1;tr.append(td);body.append(tr);}
   renderMarkers();paint();
 }
 frame.addEventListener('pointerdown',e=>{if(e.button!==0||e.target.closest('button'))return;const cell=e.target.closest('[data-cell]');if(!cell)return;
   const p={r:+cell.dataset.r,c:+cell.dataset.c};pivot=e.shiftKey&&pivot?pivot:p;drag={start:pivot,end:p,add:collecting()||e.metaKey||e.ctrlKey,inspect:!selecting(e),cell};cell.focus();e.preventDefault();paint();});
 frame.addEventListener('pointerover',e=>{const cell=e.target.closest('[data-cell]');if(!cell||!drag)return;drag.end={r:+cell.dataset.r,c:+cell.dataset.c};if(cell!==drag.cell)drag.inspect=false;paint();});
 window.addEventListener('pointerup',e=>{if(!drag)return;const d=drag;drag=null;if(!(d.inspect&&d.start.r===d.end.r&&d.start.c===d.end.c&&activate(d.cell,e)))emit([range(d.start,d.end)],d.add);paint();});
 window.addEventListener('pointercancel',()=>{drag=null;paint();});
 frame.addEventListener('keydown',e=>{
   if(e.target.closest('button'))return;const cell=e.target.closest('[data-cell]');if(!cell)return;let r=+cell.dataset.r,c=+cell.dataset.c;
   if(e.key==='Enter'||e.key===' '){e.preventDefault();pivot={r,c};if(!activate(cell,e))emit([range(pivot,pivot)],collecting()||e.metaKey||e.ctrlKey);return;}
   if(!['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.key))return;e.preventDefault();const old={r,c};
   r=Math.max(0,Math.min(dataset.data.rows.length-1,r+(e.key==='ArrowDown'?1:e.key==='ArrowUp'?-1:0)));
   c=Math.max(0,Math.min(dataset.columns.length-1,c+(e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0)));
   if(e.shiftKey){pivot??=old;emit([range(pivot,{r,c})],collecting());}else pivot={r,c};
   const next=body.querySelector('[data-r="'+r+'"][data-c="'+c+'"]');
   next.focus({preventScroll:true});next.scrollIntoView({block:'nearest',inline:'nearest'});
 });
 return {
  get dataset(){return dataset;},
  hide(){cellObservations.clear();frame.hidden=true;dataset=null;drag=null;pivot=null;hovered=null;focused=null;frame.replaceChildren();},
  previewObservation(id){hovered=id;focused=null;paint();},
  show(d,label){dataset=d;observations=[];selections=[];selected=null;drag=null;pivot=null;hovered=null;focused=null;frame.hidden=false;frame.scrollTop=0;frame.scrollLeft=0;frame.replaceChildren();
    const content=node('div');content.className='table-content';table=node('table');table.setAttribute('aria-label',label);const head=node('thead'),tr=node('tr'),corner=node('th'),all=node('button','#');all.title='Select entire table';corner.onclick=e=>{if(!activate(corner,e))emit([{row_ids:'all',column_ids:'all'}],collecting()||e.metaKey||e.ctrlKey);};corner.append(all);tr.append(corner);
    for(const column of d.columns){const th=node('th'),b=node('button',column.label+(column.unit?' / '+column.unit:''));th.scope='col';b.title='Select column '+column.label;th.onclick=e=>{if(!activate(th,e))emit([{row_ids:'all',column_ids:[column.id]}],collecting()||e.metaKey||e.ctrlKey);};th.append(b);tr.append(th);}
    head.append(tr);body=node('tbody');table.append(head,body);content.append(table);frame.append(content);renderRows();
  },
  update(options){if(!dataset)return;const markersChanged=observations.length!==options.observations.length||observations.some((a,i)=>a!==options.observations[i])||visible!==options.visible;({observations,selected,selections,visible}=options);frame.classList.toggle('collecting',collecting());if(markersChanged)renderMarkers();paint();},
  reset(){frame.scrollTop=0;frame.scrollLeft=0;},
  reveal(location){if(!dataset)return;const a=location.areas[0],r=dataset.data.rows.findIndex(r=>a.row_ids==='all'||a.row_ids.includes(r.id));
    if(r>=0){const c=dataset.columns.findIndex(c=>a.column_ids==='all'||a.column_ids.includes(c.id));body.querySelector('[data-r="'+r+'"][data-c="'+c+'"]').scrollIntoView({block:'nearest',inline:'nearest'});}
  }
 };
}
