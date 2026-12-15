import fs from 'node:fs/promises';
import path from 'node:path';
import {contractError} from './data-contract.mjs';
export const UPGRADE_MARKER = '.upgrade.json';
// Presence blocks access even if the journal is malformed or its owner exited.
// Recovery, not ordinary reads or stale-lock cleanup, clears this marker.
export async function assertNoUpgrade(root) {
  try {await fs.lstat(path.join(root,UPGRADE_MARKER));}
  catch(error) {if(error.code==='ENOENT')return;throw error;}
  throw contractError('library_upgrade_incomplete','A report conversion is running or needs recovery. Open the library to check its progress.');
}
