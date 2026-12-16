// Table locations are unions of areas. Never turn disjoint cells into a bounding rectangle.
export function tableCellSelected(areas, row, column) {
  return areas.some(a => (a.row_ids === 'all' || a.row_ids.includes(row)) &&
    (a.column_ids === 'all' || a.column_ids.includes(column)));
}
// Derive marker placement from the exact visible cell set, not the first area.
export function tableMarkerLocation(dataset, anchor) {
  const cells=[];
  for(const row of dataset.data.rows) for(const column of dataset.columns)
    if(tableCellSelected(anchor.areas,row.id,column.id)) cells.push({row_id:row.id,column_id:column.id});
  if(!cells.length)return null;
  const rows=new Set(cells.map(c=>c.row_id)),columns=new Set(cells.map(c=>c.column_id));
  const kind=cells.length===dataset.data.rows.length*dataset.columns.length?'table'
    :rows.size===1&&columns.size===dataset.columns.length?'row'
    :columns.size===1&&rows.size===dataset.data.rows.length?'column'
    :cells.length===1?'cell':'cells';
  return {kind,...cells[0]};
}
const intersects = (a,b) => a === 'all' || b === 'all' || a.some(id => b.includes(id));
export function tableLocationsOverlap(a,b) {
  return a?.kind === 'table' && b?.kind === 'table' && a.dataset_id === b.dataset_id &&
    a.areas.some(x => b.areas.some(y => intersects(x.row_ids,y.row_ids) && intersects(x.column_ids,y.column_ids)));
}
export function canonicalTableAreas(areas) {
  const records = areas.map(a => ({row_ids:a.row_ids === 'all' ? 'all' : [...new Set(a.row_ids)].sort(),
    column_ids:a.column_ids === 'all' ? 'all' : [...new Set(a.column_ids)].sort()}));
  return [...new Map(records.map(a => [JSON.stringify(a),a])).values()].sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b)));
}
export function validateTableLocation(anchor, dataset) {
  if (!dataset || dataset.kind !== 'table') throw new Error('Table anchor requires a table dataset');
  const rows=new Set(dataset.data.rows.map(r=>r.id)), columns=new Set(dataset.columns.map(c=>c.id));
  for(const area of anchor.areas) for(const [key,ids] of [['row_ids',rows],['column_ids',columns]]) {
    if(area[key] !== 'all') for(const id of area[key]) if(!ids.has(id)) throw new Error('Unknown table '+key+': '+id);
  }
}
export function tableSelectionPreview(dataset, anchor) {
  const cells=[];let count=0;
  for(const row of dataset.data.rows) for(const column of dataset.columns) {
    if(!tableCellSelected(anchor.areas,row.id,column.id)) continue;
    count++;
    if(cells.length<8){const value=row.values[column.id], shortened=typeof value==='string' && value.length>300;
      cells.push({row_id:row.id,column_id:column.id,label:column.label,...(column.unit != null ? {unit:column.unit}:{}),value:shortened?value.slice(0,300)+'…':value,...(shortened?{truncated:true}:{})});}
  }
  return {cells,selected_cell_count:count,truncated:count>cells.length || cells.some(c=>c.truncated)};
}
