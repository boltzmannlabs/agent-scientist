import path from 'node:path';
import fs from 'node:fs/promises';
import { prepareSpectra } from './preparation.mjs';

// Register only unambiguous extensions backed by an existing reader.
export const fileFormats = Object.freeze({'.swx': 'spectralworks-swx', '.swrx': 'spectralworks-swrx'});
export function createFileOpener(library, prepare = prepareSpectra) {
  const pending = new Map();
  return async function openFile(file, metadata) {
    const source = metadata?.['openai/resource']?.path;
    if (typeof source !== 'string' || !path.isAbsolute(source)) {
      throw Object.assign(new Error('This host did not provide local access to the opened file.'), {
        code: 'file_access_unavailable',
        recovery: 'Ask the agent to prepare the original file using prepare_spectra and open_report. The opaque resource URI is not a filesystem path.',
      });
    }
    const extension = path.extname(source).toLowerCase();
    const format = fileFormats[extension];
    if (!format || path.extname(file.name).toLowerCase() !== extension)
      throw Object.assign(new Error('Unsupported or mismatched file type.'), {code:'unsupported_format'});
    const stat = await fs.stat(source);
    if (!stat.isFile()) throw new Error('Select one experimental file, not a directory.');
    const key = source + ':' + stat.size + ':' + stat.mtimeMs;
    if (pending.has(key)) return pending.get(key);
    const operation = (async () => {
      const prepared = await prepare({sources:[{path:source, format}], title:path.basename(source)});
      if (!prepared.package_path) {
        const failure = prepared.results[0] ?? {};
        throw Object.assign(new Error(failure.message ?? 'Could not prepare this file.'), {
          code:failure.code ?? 'preparation_failed', recovery:failure.recovery, setup_command:failure.setup_command,
        });
      }
      const report = await library.open({package_path:prepared.package_path});
      return {...report, warnings:prepared.results.flatMap(result=>result.warnings ?? [])};
    })();
    pending.set(key, operation);
    try { return await operation; } finally { pending.delete(key); }
  };
}
