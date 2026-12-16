import {checkReportHeader} from './data-contract.mjs';
import {reportContent} from './report-schema-bundle.mjs';

// Cheap metadata checks only; numerical/chemical validation remains in the loader.
export function reportProblem(code, diagnostic) {
  return Object.assign(new Error(diagnostic), {code, diagnostic});
}
export function checkReportMetadata(doc) {
  const check=(ok,field,message)=>{if(!ok)throw reportProblem('invalid_report',field+': '+message);};
  check(doc && typeof doc==='object' && !Array.isArray(doc),'report','expected an object');
  checkReportHeader(doc);
  check(typeof doc.title==='string' && doc.title.trim(),'title','required nonblank text');
  const content = reportContent.safeParse(doc);
  if (!content.success) {
    const issue = content.error.issues[0];
    throw reportProblem('invalid_report', 'report.' + (issue.path.join('.') || 'content') + ': ' + issue.message);
  }
  check(Array.isArray(doc.views) && doc.views.length,'views','at least one view is required');
  for(const [i,v] of doc.views.entries()) {
    check(v && typeof v==='object','views['+i+']','expected an object');
    check(typeof v.title==='string' && v.title.trim(),'views['+i+'].title','required nonblank text');
    if(v.group_path!==undefined)check(Array.isArray(v.group_path) && v.group_path.every(x=>typeof x==='string'),'views['+i+'].group_path','expected text entries');
  }
}
