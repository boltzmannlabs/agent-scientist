import {RECORD_ID_PATTERN, invalidIDMessage} from './id-diagnostics.mjs';
import {z} from 'zod';
const atomId = z.string().regex(RECORD_ID_PATTERN, {error: issue => invalidIDMessage(issue.input)});
export const depiction = z.strictObject({
  coordinates: z.record(atomId, z.tuple([z.number().finite(), z.number().finite()])).describe('Complete coordinates for atoms returned by inspect_molecule with visible:true. Finite [x,y] values in arbitrary units; x right, y up.'),
  bonds: z.array(z.strictObject({from: atomId, to: atomId, style: z.enum(['wedge', 'hashed'])})).optional().describe('Optional wedge overrides for existing single or coordination bonds. From is the narrow endpoint; wedge extends towards the viewer, hashed away. Other bonds render automatically. Overrides must preserve stored stereochemistry.'),
});
