import {RECORD_ID_PATTERN, invalidIDMessage} from './id-diagnostics.mjs';
import {z} from 'zod';
import {details, context} from './details-schema.mjs';
const id=z.string().regex(RECORD_ID_PATTERN, {error: issue => invalidIDMessage(issue.input)});
const ids=z.union([z.literal('all'),z.array(id).min(1).max(10000).refine(a=>new Set(a).size===a.length,'IDs must be distinct')]);
export const tableArea=z.strictObject({row_ids:ids,column_ids:ids});
export const tableAnchor=z.strictObject({kind:z.literal('table'),dataset_id:id,areas:z.array(tableArea).min(1).max(100)})
.describe('Exact union of table areas. Each area selects row_ids × column_ids; use "all" for a whole dimension. Separate areas preserve disjoint cells. IDs refer to the dataset, never display positions.');
export const tableDataset=z.strictObject({id,kind:z.literal('table'),source_ids:z.array(id),context,details:details.optional(),
 columns:z.array(z.strictObject({id,label:z.string().trim().min(1),type:z.enum(['number','text','boolean']),unit:z.string().nullable().optional()})).min(1).max(20),
 data:z.strictObject({rows:z.array(z.strictObject({id,values:z.record(id,z.union([z.number(),z.string().max(500),z.boolean(),z.null()]))})).max(100)})
}).superRefine((d,ctx)=>{
 const issue=message=>ctx.addIssue({code:'custom',message});
 if(new Set(d.columns.map(c=>c.id)).size!==d.columns.length)issue('Duplicate column IDs');
 if(new Set(d.data.rows.map(r=>r.id)).size!==d.data.rows.length)issue('Duplicate row IDs');
 for(const row of d.data.rows){
   if(Object.keys(row.values).length!==d.columns.length || d.columns.some(c=>!Object.hasOwn(row.values,c.id))) {issue('Row '+row.id+': provide each column exactly once; use null for missing values');continue;}
   for(const c of d.columns){const v=row.values[c.id];if(v!==null && (typeof v!==({text:'string',number:'number',boolean:'boolean'}[c.type]) || typeof v==='number'&&!Number.isFinite(v)))issue('Row '+row.id+', column '+c.id+': invalid '+c.type+' value');}
 }
});
export const tableQuery=z.strictObject({dataset_id:id,areas:z.array(tableArea).min(1).max(100).optional(),offset:z.number().int().nonnegative().optional(),limit:z.number().int().min(1).max(100).optional(),expected_revision:z.string().optional()});
