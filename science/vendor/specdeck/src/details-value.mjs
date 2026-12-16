// JSON context is preserved verbatim; null at the root is reserved for clearing.
export const detailsError = 'details must be a non-null JSON value; omit the field or use update_records with unset:["details"] to clear it';
export function isDetails(value) {
  if (value === null || value === undefined) return false;
  const active = new Set(), stack = [{value}];
  while (stack.length) {
    const {value, leave} = stack.pop();
    if (leave) { active.delete(value); continue; }
    if (value === null || typeof value === 'string' || typeof value === 'boolean') continue;
    if (typeof value === 'number') { if (!Number.isFinite(value)) return false; continue; }
    if (typeof value !== 'object' || active.has(value)) return false;
    if (!Array.isArray(value) && ![Object.prototype, null].includes(Object.getPrototypeOf(value))) return false;
    if (Object.getOwnPropertySymbols(value).length) return false;
    active.add(value); stack.push({value, leave:true});
    // Array.from also exposes holes as undefined rather than silently storing null.
    for (const child of Array.isArray(value) ? Array.from(value) : Object.values(value)) stack.push({value:child});
  }
  return true;
}
export function assertRecordDetails(record, path) {
  if (record?.context !== undefined && typeof record.context !== 'string') throw new Error(path + '.context must be text');
  if (record?.details !== undefined && !isDetails(record.details)) throw new Error(path + '.details: ' + detailsError);
}
// Return separate key/value strings so phrases cannot match across boundaries.
export function detailsSearchValues(value) {
  const result = [], stack = value === undefined ? [] : [value];
  while (stack.length) {
    const item = stack.pop();
    if (item !== null && typeof item === 'object') {
      if (Array.isArray(item)) { for (const child of item) stack.push(child); }
      else for (const [key, child] of Object.entries(item)) { result.push(key.toLowerCase()); stack.push(child); }
    } else result.push(String(item).toLowerCase());
  }
  return result;
}
