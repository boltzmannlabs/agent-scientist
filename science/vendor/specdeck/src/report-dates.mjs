// Runtime-owned report dates. Missing dates remain unknown until explicit migration.
export function reportDates(doc) {
  return {created_at:doc.created_at ?? null, updated_at:doc.updated_at ?? null};
}
export function initializeReportDates(doc) {
  const now=new Date().toISOString();
  return {...doc,created_at:now,updated_at:now};
}
export function preserveReportDates(doc,previous) {
  const result={...doc};
  for(const key of ['created_at','updated_at']) {
    delete result[key];
    if(Object.hasOwn(previous,key))result[key]=previous[key];
  }
  return result;
}
export function validateReportDates(doc) {
  for(const key of ['created_at','updated_at']) {
    const value=doc[key];
    if(value!==undefined && value!==null && (typeof value!=='string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/.test(value) || !Number.isFinite(Date.parse(value)) || new Date(value).toISOString().slice(0,19)!==value.slice(0,19)))
      throw new Error(key+': expected a UTC ISO timestamp');
  }
  if(doc.created_at && doc.updated_at && Date.parse(doc.created_at)>Date.parse(doc.updated_at))throw new Error('updated_at must not precede created_at');
}
