import {isDeepStrictEqual} from 'node:util';

// One explicit saved-format conversion, never an authoring alias. Unknown
// configuration remains unknown and fails the current schema during preflight.
const object = v => v !== null && typeof v === 'object' && !Array.isArray(v);
function insert(record, path, value, location) {
  if (record.details === undefined) record.details = {};
  let target=record.details;
  for (const key of path.slice(0,-1)) {
    if (!object(target)) throw new Error(location+': metadata conflicts with non-object details; review before conversion');
    if (!Object.hasOwn(target,key)) Object.defineProperty(target,key,{value:{},writable:true,enumerable:true,configurable:true});
    target=target[key];
  }
  const key=path.at(-1);
  if (!object(target) || Object.hasOwn(target,key) && !isDeepStrictEqual(target[key],value))
    throw new Error(location+': metadata conflicts with details.'+path.join('.')+'; review before conversion');
  Object.defineProperty(target,key,{value,writable:true,enumerable:true,configurable:true});
}
function move(from, keys, owner, prefix, location) {
  for (const key of keys) if (Object.hasOwn(from,key)) {
    insert(owner,[...prefix,key],from[key],location); delete from[key];
  }
}
export function convertMetadataV1(doc) {
  for (const source of doc.sources??[])
    move(source,Object.keys(source).filter(k=>!['id','context','details'].includes(k)),source,[],'Source '+source.id);
  for (const d of doc.datasets??[]) {
    move(d,['processing','provenance','scan_index','retention_time_min','channel_index','channel_label','representation','vendor_field_index','vendor_peak_index'],d,[],'Dataset '+d.id);
    for (const [axis,a] of Object.entries(d.axes??{})) move(a,['description'],d,['axes',axis],'Dataset '+d.id);
  }
  for (const [id,m] of Object.entries(doc.molecules??{})) move(m,['provenance','name'],m,[],'Molecule '+id);
  for (const e of doc.entities??[]) move(e,['properties','provenance'],e,[],'Entity '+e.id);
  for (const a of doc.assignment_alternatives??[]) move(a,['provenance'],a,[],'Assignment alternative '+a.id);
  for (const a of doc.annotations??[]) {
    move(a,['measurements','provenance'],a,[],'Observation '+a.id);
    const i=a.integral;
    if (!i) continue;
    move(i,['provenance','note','details'],a,['integral'],'Integral '+a.id);
    if (i.normalization) move(i.normalization,['kind'],a,['integral','normalization'],'Integral '+a.id);
    if (i.mode==='provided') move(i,['baseline'],a,['integral'],'Integral '+a.id);
    for (const field of ['baseline','normalization','curve'])
      if (i[field]) move(i[field],['note','provenance'],a,['integral',field],'Integral '+a.id);
  }
  for (const a of doc.assets??[]) move(a,['provenance'],a,[],'Asset '+a.id);
  return {...doc,schema_version:'2.0.0'};
}
