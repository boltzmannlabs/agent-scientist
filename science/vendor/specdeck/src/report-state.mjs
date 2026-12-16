import {preserveReportDates} from './report-dates.mjs';
// Shared persistence and reference integrity for browser and MCP access.
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import {isDeepStrictEqual} from 'node:util';
import { requireValue, loadDocument, materializedDocument, reportRevision } from './package.mjs';
import { checkMoleculeIdentity } from './molecules.mjs';
import { checkAssetIdentity } from './assets.mjs';
import { applyEdits, mutationReceipt } from './report-operations.mjs';
export async function atomic(filename, value) {
  const tmp = filename + "." + crypto.randomUUID() + ".tmp";
  try {
    await fs.writeFile(tmp, JSON.stringify(value), { flag: "wx", mode: 0o600 });
    await fs.rename(tmp, filename);
  } finally {
    await fs.rm(tmp, { force: true });
  }
}
export async function readJSON(filename, fallback) {
  try {
    return JSON.parse(await fs.readFile(filename, "utf8"));
  } catch (e) {
    if (e.code === "ENOENT") return fallback;
    throw e;
  }
}
export async function acceptReport(pkg, body, base, edit, options = {}) {
  requireValue(body.base_revision === pkg.revision, 'Revision conflict; inspect the current report before publishing');
  const candidate=preserveReportDates(edit ? applyEdits(pkg, body.edit) : body.package,pkg.doc);
  const next=await loadDocument(candidate,{base,store:pkg.store,previous:pkg,...options});
  requireValue(next.doc.id === pkg.doc.id, 'Publish must retain package id');
  checkMoleculeIdentity(pkg, next);
  checkAssetIdentity(pkg, next);
  const document = materializedDocument(next);
  if (isDeepStrictEqual(document, materializedDocument(pkg)))
    return {document, accepted:pkg, receipt:mutationReceipt(pkg, pkg, edit ? body.edit : undefined)};
  document.updated_at=new Date(Math.max(Date.now(),Date.parse(pkg.doc.updated_at)||0,Date.parse(pkg.doc.created_at)||0)).toISOString();
  // Date metadata does not change derived scientific state.
  next.doc=document;
  next.revision=reportRevision(next);
  const accepted=next;
  return {document, accepted, receipt: mutationReceipt(pkg, accepted, edit ? body.edit : undefined)};
}
