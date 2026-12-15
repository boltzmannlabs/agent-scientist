// Shared authored-ID diagnostics; keep quoted values and lists small for tool errors.
export const RECORD_ID_PATTERN = /^(?!\.{1,2}$)[\w.-]+$/;
export const ID_RULE = 'use ASCII letters, digits, underscore, dot or hyphen; "." and ".." alone are invalid';
export function quotedID(value) {
  if (typeof value !== 'string') return value === undefined ? '<missing>' : '<non-string ID>';
  return JSON.stringify(value.length > 128 ? value.slice(0,125) + '...' : value);
}
export function idList(values) {
  const ids = [...new Set(values)];
  return ids.slice(0,5).map(quotedID).join(', ') + (ids.length > 5 ? ' ... and ' + (ids.length-5) + ' more' : '');
}
export function duplicateIDs(values) {
  const seen = new Set(), duplicates = new Set();
  for (const id of values) { if (seen.has(id)) duplicates.add(id); seen.add(id); }
  return [...duplicates];
}
export function invalidIDMessage(value) { return 'invalid ID ' + quotedID(value) + '; ' + ID_RULE; }
export function recordIDsError(ids, label) {
  const invalid = ids.findIndex(id => typeof id !== 'string' || !RECORD_ID_PATTERN.test(id));
  if (invalid !== -1) return label + ': ' + invalidIDMessage(ids[invalid]);
  const duplicates = duplicateIDs(ids);
  return duplicates.length ? label + ': duplicate IDs: ' + idList(duplicates) : null;
}
