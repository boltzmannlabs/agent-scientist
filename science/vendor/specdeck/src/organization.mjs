// Folder and Trash records are authoritative, not a rebuildable index.
import fs from 'node:fs/promises';
import {assertNoUpgrade} from './upgrade-state.mjs';
import path from 'node:path';
import {ORGANIZATION_FORMAT_VERSION, contractError} from './data-contract.mjs';
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const keys = (value, allowed) => Object.keys(value).every(key => allowed.includes(key));
const safeID = value => typeof value === 'string' && /^[\w-]{1,200}$/.test(value) && !['__proto__','constructor','prototype'].includes(value);
export function validateOrganization(value) {
  const check = (ok, message) => {if (!ok) throw contractError('invalid_organization', message);};
  check(object(value), 'Library organisation must be an object.');
  if (value.format_version === undefined) {
    validateOrganization({...value, format_version:ORGANIZATION_FORMAT_VERSION});
    throw contractError('library_upgrade_required', 'The library folder index needs upgrading before changes can be saved.');
  }
  if (value.format_version !== ORGANIZATION_FORMAT_VERSION)
    throw contractError('unsupported_organization_format', 'Unsupported library organisation format ' + String(value.format_version) + '. Update SpecDeck or explicitly migrate the library before changing it.');
  check(keys(value, ['format_version','folders','reports']) && object(value.folders) && object(value.reports), 'Invalid library organisation fields.');
  for (const [id, name] of Object.entries(value.folders))
    check(safeID(id) && typeof name === 'string' && name.trim().length > 0 && name.trim().length <= 200, 'Invalid saved folder.');
  for (const [id, entry] of Object.entries(value.reports)) {
    check(/^[a-f0-9]{24}$/.test(id) && object(entry) && keys(entry, ['folder_id','deleted_at']), 'Invalid report organisation record.');
    check(entry.folder_id === undefined || entry.folder_id === null || (typeof entry.folder_id === 'string' && Object.hasOwn(value.folders, entry.folder_id)), 'Unknown saved folder reference.');
    check(entry.deleted_at === undefined || (typeof entry.deleted_at === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(entry.deleted_at) && Number.isFinite(Date.parse(entry.deleted_at))), 'Invalid Trash timestamp.');
  }
  return value;
}
export async function readOrganization(root, {required = false, allowLegacyRead = false} = {}) {
  await assertNoUpgrade(root);
  let raw;
  try {raw = await fs.readFile(path.join(root, 'organization.json'), 'utf8');}
  catch (error) {
    if (error.code === 'ENOENT' && !required) return {format_version:ORGANIZATION_FORMAT_VERSION, folders:{}, reports:{}};
    throw error;
  }
  let value;
  try {value = JSON.parse(raw);}
  catch (error) {if (error instanceof SyntaxError) throw contractError('invalid_organization', 'Library organisation JSON is damaged. Restore its backup before changing the library.'); throw error;}
  if (allowLegacyRead && object(value) && value.format_version === undefined) {
    validateOrganization({...value,format_version:ORGANIZATION_FORMAT_VERSION});
    return value; // Read-only interpretation; never stamp or save a legacy index.
  }
  return validateOrganization(value);
}
