import {RECORD_ID_PATTERN, invalidIDMessage} from './id-diagnostics.mjs';
import {z} from 'zod';
import {depiction} from './depiction-schema.mjs';
import {ARROWS} from '../web/scheme-contract.mjs';
const id=z.string().regex(RECORD_ID_PATTERN, {error: issue => invalidIDMessage(issue.input)});
const point=z.tuple([z.number().finite(),z.number().finite()]);
const common={id,caption:z.string().max(20000).optional(),position:point.optional(),size:z.tuple([z.number().min(24).max(2000),z.number().min(24).max(2000)]).optional()};
const endpoint=z.union([
  z.object({item:id,anchor:z.tuple([z.number().min(0).max(1),z.number().min(0).max(1)]).optional()}).strict(),
  z.object({group:id,anchor:z.tuple([z.number().min(0).max(1),z.number().min(0).max(1)]).optional()}).strict(),
]);
export const schemeFields={
  items:z.array(z.discriminatedUnion('kind',[
    z.object({...common,kind:z.literal('molecule'),molecule_id:id,depiction:depiction.optional().describe('Optional custom 2D depiction for this occurrence. Use only when the molecule’s default drawing is inadequate. Reuses its atom IDs and evidence links.'),representation:z.enum(['2d','3d']).optional().describe("Defaults to 2D. Set \"3d\" only when the user explicitly requests interactive 3D. Requires stored geometry; supplying geometry alone does not enable 3D display."),orientation:z.tuple([z.number(),z.number(),z.number().min(0.3).max(4)]).optional().describe('3D initial yaw, pitch in radians and zoom; requires stored geometry.')} ).strict(),
    z.object({...common,kind:z.literal('text'),text:z.string().min(1).max(2000),molecule_id:id.optional()}).strict(),
    z.object({...common,kind:z.literal('image'),asset_id:id,alt:z.string().min(1),molecule_id:id.optional()}).strict(),
  ])).min(1).max(200).optional(),
  groups:z.array(z.object({id,item_ids:z.array(id).min(1),separator:z.enum(['plus','none']).optional(),position:point.optional()}).strict()).max(200).optional(),
  connections:z.array(z.object({id,from:endpoint,to:endpoint,arrow:z.enum(ARROWS).optional(),above:z.string().max(20000).optional(),below:z.string().max(20000).optional(),via:z.array(point).max(8).optional().describe('One point gives a quadratic curve; multiple points give a polyline in diagram units.')} ).strict()).max(400).optional(),
  layout:z.object({kind:z.enum(['flow','cycle','manual']),direction:z.enum(['right','down']).optional(),order:z.array(id).optional().describe('Cycle: ordered top-level item/group IDs, at least three.')} ).strict().optional(),
  steps:z.array(z.object({from:z.array(id).min(1),to:z.array(id).min(1),label:z.string().optional(),arrow:z.enum(ARROWS).optional()}).strict()).min(1).optional().describe('Legacy row shorthand. Supply steps OR items; never both.'),
};
