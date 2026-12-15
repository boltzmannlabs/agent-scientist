// Partial updates use authored records and the same complete-record schemas as imports.
import {recordUpdates, record, dataset, molecule, entity, assignmentAlternative, annotation, view, report, reportAsset, ZodError} from './report-schema-bundle.mjs';
import {requireValue} from './package.mjs';
const schemas = {report, sources:record, datasets:dataset, molecules:molecule, entities:entity, assignment_alternatives:assignmentAlternative, annotations:annotation, views:view, assets:reportAsset};
const only = {report:['title','summary','explanation','context','details'], assets:['context','details']};
const protectedFields = {
  molecules:['smiles','graph','atoms','bonds','hydrogen_reference','svg','width','height','canonical_smiles','formula','fingerprint','stereo_notes','atom_count'],
  sources:['data','bounds','fingerprint','lengths','counts'],
  datasets:['columns','data','kind','bounds','fingerprint','lengths','counts'],
  views:['kind'],
};
export function applyRecordUpdates(doc, payload) {
  const {updates} = recordUpdates.parse(payload);
  // Clone the candidate, including nested metadata, before any validation or normalization.
  const next = structuredClone(doc);
  for (const [index, {target, set = {}, unset = []}] of updates.entries()) {
    const {section, id} = target;
    const records = section === 'molecules' ? next.molecules : next[section];
    const old = section === 'report' ? next : section === 'molecules'
      ? (Object.hasOwn(records ?? {}, id) ? records[id] : undefined)
      : records?.find(r => r.id === id);
    requireValue(old !== undefined, 'Unknown ' + section + ' ID: ' + id);
    for (const field of [...Object.keys(set), ...unset]) {
      requireValue(field !== 'id' && !((protectedFields[section] ?? []).includes(field)) &&
        (!only[section] || only[section].includes(field)),
        section + (id ? ' ' + id : '') + ': field "' + field + '" cannot be changed with update_records');
    }
    const updated = {...old, ...set};
    for (const field of unset) delete updated[field];
    // Parse for validation, not projection: retain authored extension metadata verbatim.
    const validated = schemas[section].safeParse(updated);
    if (!validated.success) throw new ZodError(validated.error.issues.map(issue => ({...issue, path:['updates',index,section,...(id ? [id] : []),...issue.path]})));
    if (section === 'report') {
      for (const field of unset) delete next[field];
      Object.assign(next, set);
    } else if (section === 'molecules') Object.defineProperty(records, id, {value:updated, enumerable:true, configurable:true, writable:true});
    else records[records.indexOf(old)] = updated;
  }
  return next;
}
