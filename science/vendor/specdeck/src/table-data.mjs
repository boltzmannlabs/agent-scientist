import {tableQuery} from './report-schema-bundle.mjs';
import {validateTableLocation, tableCellSelected} from '../web/table-model.mjs';
// Shared by MCP inspection and both viewer transports; values stay out of report summaries.
export function inspectTable(pkg,input,{maxBytes=65536}={}) {
 const q=tableQuery.parse(input), d=pkg.datasets.get(q.dataset_id);
 if(!d || d.kind!=='table')throw new Error('Unknown table dataset: '+q.dataset_id);
 if(q.expected_revision!==undefined && q.expected_revision!==pkg.revision)throw new Error('Revision conflict; inspect the current report');
 const areas=q.areas??[{row_ids:'all',column_ids:'all'}];
 validateTableLocation({kind:'table',dataset_id:d.id,areas},d);
 const columns=d.columns.filter(c=>areas.some(a=>a.column_ids==='all'||a.column_ids.includes(c.id)));
 const matched=d.data.rows.filter(r=>areas.some(a=>a.row_ids==='all'||a.row_ids.includes(r.id)));
 const offset=q.offset??0,limit=q.limit??100,rows=[];let bytes=0;
 for(const row of matched.slice(offset,offset+limit)) {
   const item={id:row.id,values:Object.fromEntries(columns.filter(c=>tableCellSelected(areas,row.id,c.id)).map(c=>[c.id,row.values[c.id]]))};
   const size=Buffer.byteLength(JSON.stringify(item));
   if(bytes+size>maxBytes){if(!rows.length)throw new Error('Table row exceeds response limit; select fewer columns');break;}
   rows.push(item);bytes+=size;
 }
 return {id:pkg.doc.id,dataset_id:d.id,revision:pkg.revision,columns,rows,total:matched.length,offset,limit,next_offset:offset+rows.length<matched.length?offset+rows.length:null};
}
