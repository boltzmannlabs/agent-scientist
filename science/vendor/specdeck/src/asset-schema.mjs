import {z} from 'zod';
import {RECORD_ID_PATTERN, invalidIDMessage} from './id-diagnostics.mjs';
import {details, context} from './details-schema.mjs';

// One retained-asset input contract for image views and reaction schemes.
export const assetInput = z.object({
  id:z.string().regex(RECORD_ID_PATTERN, {error: issue => invalidIDMessage(issue.input)}),
  file:z.string().min(1),
  context,details:details.optional(),

}).strict();

// Complete reports can carry already retained images. Decoding still verifies
// the bytes and derives dimensions/hash; these fields never replace that check.
export const reportAsset = z.union([assetInput, z.object({id:assetInput.shape.id,blob:z.string().regex(/^sha256:[a-f0-9]{64}$/),context,details:details.optional(),mime_type:z.enum(["image/png","image/webp","image/svg+xml"]).optional(),width:z.number().positive().optional(),height:z.number().positive().optional(),sha256:z.string().regex(/^[a-f0-9]{64}$/).optional()}).strict(), z.object({
  id: assetInput.shape.id,
  context,details:details.optional(),
  data: z.string().min(1),
  mime_type: z.enum(['image/png', 'image/webp', 'image/svg+xml']).optional(),
  width: z.number().positive().optional(),
  height: z.number().positive().optional(),
  sha256: z.string().regex(/^[a-f0-9]{64}$/).optional(),
}).strict()]);
