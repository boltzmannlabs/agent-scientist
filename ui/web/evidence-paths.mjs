import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const evidenceRoot = fileURLToPath(new URL('../../../evidence/', import.meta.url));
mkdirSync(evidenceRoot, { recursive: true });
export const evidencePath = name => join(evidenceRoot, name);
