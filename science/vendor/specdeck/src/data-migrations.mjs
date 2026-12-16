import {convertMetadataV1} from './metadata-migration.mjs';
import {checkReportHeader,REPORT_FORMAT,REPORT_SCHEMA_VERSION,ORGANIZATION_FORMAT_VERSION} from './data-contract.mjs';
import {validateOrganization} from './organization.mjs';

// Explicit edges, rather than version arithmetic. Retained steps must not change
// meaning when a later schema becomes current. No input is mutated on failure.
export function applyMigrationPath(document, {versionOf,target,steps}) {
  let version=versionOf(document);const route=[],seen=new Set();
  while(version!==target) {
    if(seen.has(version))throw new Error('Cyclic migration path');
    seen.add(version);
    const matches=steps.filter(step=>step.from===version);
    if(matches.length!==1)throw new Error('No unambiguous migration path from '+String(version));
    route.push(matches[0]);version=matches[0].to;
  }
  let result=structuredClone(document);
  for(const step of route) {
    result=step.convert(result);
    if(versionOf(result)!==step.to)throw new Error('Migration did not produce its declared format');
  }
  return result;
}
const reportVersion=doc=>doc?.format==='specdeck-viewer-v1'&&doc.schema_version===undefined?'legacy'
  :doc?.format===REPORT_FORMAT?doc.schema_version:undefined;
export function convertReport(doc) {
  const steps=[{from:'legacy',to:'1.0.0',convert:value=>({...value,format:'specdeck-report',schema_version:'1.0.0'})},{from:'1.0.0',to:'2.0.0',convert:convertMetadataV1}];
  // Known older versions must reach the registry before current-header checks.
  if(!steps.some(step=>step.from===reportVersion(doc)))checkReportHeader(doc);
  return applyMigrationPath(doc,{versionOf:reportVersion,target:REPORT_SCHEMA_VERSION,steps});
}
export function convertOrganization(doc) {
  const value=applyMigrationPath(doc,{versionOf:value=>value?.format_version===undefined?'legacy':value.format_version,target:ORGANIZATION_FORMAT_VERSION,steps:[{
    from:'legacy',to:1,convert:value=>({...value,format_version:1}),
  }]});
  return validateOrganization(value);
}
