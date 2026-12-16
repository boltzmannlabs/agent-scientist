import fs from 'node:fs/promises';
import crypto from 'node:crypto';
const digest = text => crypto.createHash('sha256').update(text).digest('hex');
export async function readMetadata(filename, valid) {
  let raw;
  try {raw = await fs.readFile(filename, 'utf8');}
  catch (error) {if (error.code === 'ENOENT') return null; throw error;}
  let record;
  try {record = JSON.parse(raw);}
  catch (error) {if (error instanceof SyntaxError) return null; throw error;}
  const body = record?.body;
  if (!body || typeof body !== 'object' || Array.isArray(body) || record.checksum !== digest(JSON.stringify(body)) || !valid(body)) return null;
  return body;
}
export async function writeMetadata(filename, body) {
  const temporary = filename + '.' + crypto.randomUUID() + '.tmp';
  try {
    await fs.writeFile(temporary, JSON.stringify({body, checksum:digest(JSON.stringify(body))}), {flag:'wx', mode:0o600});
    await fs.rename(temporary, filename);
  } finally {await fs.rm(temporary, {force:true});}
}
