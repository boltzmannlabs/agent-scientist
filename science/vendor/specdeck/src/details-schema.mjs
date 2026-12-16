import {z} from 'zod';
import {isDetails, detailsError} from './details-value.mjs';

// Nested content is arbitrary JSON, not a recursive scientific schema. Keep the
// advertised schema compact and enforce JSON integrity with the runtime validator.
export const details = z.unknown().refine(isDetails, detailsError)
  .meta({type:['object', 'array', 'string', 'number', 'boolean']})
  .describe('Optional supporting metadata, including supporting measurements, processing notes and provenance, as freeform JSON: objects, arrays, strings, numbers or booleans. Nested null is allowed; omit for no details. Stored and inspectable, not displayed.');

export const context = z.string().optional().describe('Optional background for future analysis; stored and inspectable, not displayed. Put human-important findings and caveats in summary or explanation.');
