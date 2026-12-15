import {entrypointMetadata, displayMetadata} from '../hosts/codex/server.mjs';
import fs from 'node:fs/promises';
import {migrationStatus,startMigration} from './migration-job.mjs';
import { fileFormats, createFileOpener } from './file-opening.mjs';
import { specdeckNavigationIcon } from './branding.mjs';
import crypto from 'node:crypto';
import { ResourceTemplate } from '@modelcontextprotocol/server';
import { z } from 'zod';
import { errorDetails } from './errors.mjs';
import {strictToolInput} from './tool-input.mjs';
import { ReportLibrary } from './report-library.mjs';

export const library = new ReportLibrary();
const uiHTML = await fs.readFile(new URL('../web/native.html', import.meta.url), 'utf8');
export const UI_URI = 'ui://specdeck/viewer-' + crypto.createHash('sha256').update(uiHTML).digest('hex').slice(0,16) + '.html';
const reportId = z.string().regex(/^[a-f0-9]{24}$/);
const libraryFields = {
  report_id: reportId.describe('Report to rename.'),
  report_ids: z.array(reportId).min(1).max(100).describe('Reports to move, trash, restore or permanently delete.'),
  folder_id: z.string().uuid().nullable().describe('Destination for move_reports (null means Unfiled); folder to rename or delete (UUID required).'),
  name: z.string().trim().min(1).max(200).describe('New name for rename_report, create_folder or rename_folder.'),
  expected_revision: z.string().describe('Current report revision, required for rename_report.'),
};
const libraryRequiredFields = {
  rename_report: ['report_id', 'expected_revision', 'name'],
  move_reports: ['report_ids', 'folder_id'],
  trash_reports: ['report_ids'],
  restore_reports: ['report_ids'],
  delete_reports: ['report_ids'],
  create_folder: ['name'],
  rename_folder: ['folder_id', 'name'],
  delete_folder: ['folder_id'],
};
// Publish fields at the root for hosts that cannot expose top-level unions.
const libraryInput = z.object({
  action: z.enum(Object.keys(libraryRequiredFields)),
  ...Object.fromEntries(Object.entries(libraryFields).map(([key, schema]) => [key, schema.optional()])),
}).superRefine((value, context) => {
  for (const key of libraryRequiredFields[value.action]) {
    // Supplied fields were already validated by the object schema.
    const missing = value[key] === undefined;
    const forbiddenNull = key === 'folder_id' && value.action !== 'move_reports' && value[key] === null;
    if (!missing && !forbiddenNull) continue;
    const schema = key === 'folder_id' && value.action !== 'move_reports'
      ? libraryFields.folder_id.unwrap() : libraryFields[key];
    const result = schema.safeParse(value[key]);
    if (!result.success) for (const issue of result.error.issues) {
      context.addIssue({...issue, path: [key, ...issue.path]});
    }
  }
});
export const renderMetadata = {ui: {resourceUri: UI_URI}};
const safe = handler => async (args, context) => {
  try { return {structuredContent: {result: await handler(args, context)}, content: []}; }
  catch(e) { return {isError: true, content: [{type: 'text', text: JSON.stringify(errorDetails(e))}]}; }
};
export function registerNativeUI(server, mutationResult, libraryResult) {
  const migrationResult=z.object({result:z.object({
    status:z.enum(['idle','running','complete','failed','recovery_required']),
    stage:z.string().optional(),completed:z.number().int().nonnegative().optional(),total:z.number().int().nonnegative().optional(),
    backup:z.string().optional(),message:z.string().optional(),
  })});
  server.registerTool('viewer_migration_status',{
    title:'Report conversion status',description:'Check conversion progress for the connected library.',inputSchema:strictToolInput(z.object({})),outputSchema:migrationResult,
    _meta:{ui:{visibility:['app']}},annotations:{readOnlyHint:true,destructiveHint:false,openWorldHint:false},
  },safe(()=>migrationStatus(library.root)));
  server.registerTool('viewer_migration',{
    title:'Convert saved reports',description:'Start or recover a deterministic conversion of the connected library, preserving a backup.',
    inputSchema:strictToolInput(z.object({action:z.enum(['start','recover'])})),outputSchema:migrationResult,
    _meta:{ui:{visibility:['app']}},annotations:{readOnlyHint:false,destructiveHint:true,openWorldHint:false},
  },safe(({action})=>startMigration(library.root,action)));
  const fileSchema = z.object({name:z.string().min(1),resourceUri:z.string().min(1)});
  const openFile = createFileOpener(library);
  server.registerTool('specdeck_file', {
    title:'Open file in SpecDeck', description:'Display a supported experimental file selected in the host.',
    inputSchema:strictToolInput(z.object({file:fileSchema.strict()})), outputSchema:z.object({result:z.object({file:fileSchema})}),
    icons:[specdeckNavigationIcon], annotations:{readOnlyHint:true,destructiveHint:false,openWorldHint:false},
    _meta:{ui:{resourceUri:UI_URI,visibility:['app']},...entrypointMetadata('file', {extensions:Object.keys(fileFormats)})},
  }, safe(({file})=>({file})));
  server.registerTool('viewer_open_file', {
    title:'Load selected experimental file', description:'Prepare the file supplied by the native file host and save its report. Originals are unchanged.',
    inputSchema:strictToolInput(z.object({file:fileSchema.strict()})),
    outputSchema:z.object({result:z.object({report_id:z.string(),id:z.string(),title:z.string(),revision:z.string(),reused:z.boolean(),warnings:z.array(z.string())})}),
    annotations:{readOnlyHint:false,destructiveHint:false,openWorldHint:false},
    _meta:{ui:{visibility:['app']}},
  }, safe(({file},context)=>openFile(file,context.mcpReq._meta)));
  for (const [name, title, type] of [['specdeck_home','SpecDeck','global'],['specdeck_panel','Spectra and molecules','thread']]) {
    server.registerTool(name, {
      title, description: 'Open the SpecDeck report library.', inputSchema: strictToolInput(z.object({})), icons: [specdeckNavigationIcon],
      outputSchema: z.object({result:z.union([libraryResult,z.object({status:z.literal('loading')})])}),
      annotations: {readOnlyHint: true, destructiveHint: false, openWorldHint: false},
      _meta: {ui: {resourceUri: UI_URI, visibility: type === 'global' ? ['app','model'] : ['app']}, ...entrypointMetadata(type)},
    }, safe(() => ({status: 'loading'})));
  }
  server.registerResource('specdeck-viewer', UI_URI, {title: 'SpecDeck', mimeType: 'text/html;profile=mcp-app'}, async () => ({contents: [{
    uri: UI_URI, mimeType: 'text/html;profile=mcp-app',
    text: uiHTML,
    _meta: {ui: {prefersBorder: false, csp: {connectDomains: [], resourceDomains: []}},
      ...displayMetadata()},
  }]}));
  for(const [name,uri] of [['report-state','specdeck://reports/{report_id}/state'],['report-changes','specdeck://reports/{report_id}/state/{known}']]) server.registerResource(name, new ResourceTemplate(uri, {list: undefined}),
    {mimeType: 'application/json'}, async (uri, v) => {
      try {
        return {contents: [{uri: uri.href, mimeType: 'application/json', text: JSON.stringify(await library.state(v.report_id, v.known))}]};
      } catch(error) {
        // Resource errors carry the same safe diagnostic envelope as tool errors.
        throw new Error(JSON.stringify(errorDetails(error)));
      }
    });
  server.registerResource('report-table',new ResourceTemplate('specdeck://reports/{report_id}/tables/{dataset_id}/{revision}/{offset}',{list:undefined}),
    {mimeType:'application/json'},async(uri,v)=>({contents:[{uri:uri.href,mimeType:'application/json',text:JSON.stringify(await library.table(v.report_id,{dataset_id:v.dataset_id,expected_revision:v.revision,offset:Number(v.offset),limit:100},{maxBytes:2097152}))}]}));
  server.registerResource('report-array', new ResourceTemplate('specdeck://reports/{report_id}/arrays/{dataset_id}/{axis}/{revision}/{offset}/{count}', {list: undefined}),
    {mimeType: 'application/octet-stream'}, async (uri, v) => ({contents: [{uri: uri.href, mimeType: 'application/octet-stream',
      blob: (await library.array(v.report_id, v.dataset_id, v.axis, v.revision, Number(v.offset), Number(v.count))).toString('base64')}]}));
  server.registerResource('report-asset',new ResourceTemplate('specdeck://reports/{report_id}/assets/{asset_id}/{revision}',{list:undefined}),
    {mimeType:'application/json'},async(uri,v)=>({contents:[{uri:uri.href,mimeType:'application/json',text:JSON.stringify(await library.asset(v.report_id,v.asset_id,v.revision))}]}));
  server.registerResource('report-note', new ResourceTemplate('specdeck://reports/{report_id}/note', {list:undefined}),
    {mimeType:'application/json'}, async (uri, v) => ({contents:[{uri:uri.href,mimeType:'application/json',text:JSON.stringify(await library.note(v.report_id))}]}));
  server.registerResource('report-thumbnail', new ResourceTemplate('specdeck://reports/{report_id}/thumbnail', {list:undefined}),
    {mimeType:'application/json'}, async (uri, v) => ({contents:[{uri:uri.href,mimeType:'application/json',text:JSON.stringify(await library.thumbnail(v.report_id))}]}));
  server.registerTool('manage_library', {
    title: 'Manage library', description: 'Rename reports and organize folders. Move, trash or restore 1–100 report IDs per call; duplicates count once. Batches validate all IDs before saving; retries leave matching reports unchanged. Use folder_id:null for Unfiled. Trash is recoverable; folder removal keeps reports and originals are unchanged.',
    inputSchema: strictToolInput(libraryInput),
    outputSchema:z.object({result:z.union([mutationResult,z.object({ok:z.literal(true),changed:z.number().int().nonnegative(),unchanged:z.number().int().nonnegative()}),z.object({ok:z.literal(true),folder_id:z.string().uuid().optional()})])}),
    _meta:{ui:{visibility:['app','model']}}, annotations:{readOnlyHint:false,destructiveHint:true,openWorldHint:false},
  }, safe(value => library.organize(value)));
}
