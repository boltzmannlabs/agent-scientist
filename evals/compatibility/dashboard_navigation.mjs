import { createRequire } from 'node:module';
import { readFile, writeFile } from 'node:fs/promises';
const root=new URL('../../',import.meta.url);
const require=createRequire(new URL('ui/web/package.json',root));
const {chromium}=require('playwright');
const [origin,workspace,evidence]=process.argv.slice(2);
if(!origin || !workspace || !evidence)throw new Error('Expected owned origin, workspace and evidence prefix');
const browser=await chromium.launch({headless:true});
const page=await browser.newPage({viewport:{width:1440,height:1000}});
const errors=[],failed=[],blocked=[],recovered=[],pages=[];
page.on('pageerror',e=>errors.push(e.message));
page.on('response',r=>{if(r.status()>=400 && new URL(r.url()).pathname.startsWith('/api/'))failed.push({path:new URL(r.url()).pathname,status:r.status()});});
await page.route('**/*',async route=>{
 const request=route.request(),url=new URL(request.url());
 if(url.protocol.startsWith('http') && url.origin!==origin){blocked.push({host:url.hostname,method:request.method()});return route.abort();}
 if(request.method()==='POST' && /chat|completions|login|authenticate/.test(url.pathname)){blocked.push({path:url.pathname,method:request.method()});return route.abort();}
 // Native local file browsing defaults to the host home. This audit chooses
 // its own workspace explicitly, as a user can, without inspecting live files.
 if(request.method()==='GET' && url.pathname==='/api/files' && !url.searchParams.has('path')){
  url.searchParams.set('path',workspace);return route.continue({url:url.href});
 }
 return route.continue();
});
const source=await readFile(new URL('ui/web/src/App.tsx',root),'utf8');
const routes=source.match(/const BUILTIN_ROUTES_CORE[\s\S]*?\n};/)?.[0];
if(!routes)throw new Error('Native SCI route registry not found');
const paths=[...new Set(['/', '/chat', ...[...routes.matchAll(/"(\/[^"\n]*)"\s*:/g)].map(m=>m[1]), '/science'])];
let result;
try{
 for(const path of paths){
  await page.goto(origin+path);await page.waitForTimeout(1000);
  const skip=page.getByRole('button',{name:/Skip intro/});if(await skip.isVisible())await skip.click();
  await page.locator('div.py-24.items-center.justify-center').first().waitFor({state:'hidden',timeout:30000});
  if(path==='/profiles/new')await page.getByLabel('Science profile name',{exact:true}).waitFor();
  if(path==='/science')await page.getByRole('heading',{name:'Agent Scientist',exact:true}).waitFor();
  if(path==='/manual'){
   const manual=page.getByRole('article',{name:'Documentation'});
   await manual.getByText('Agent Scientist — Boltzmann Labs',{exact:true}).waitFor();
   if(!(await manual.innerText()).includes('/boltzmann_login'))throw new Error('Bundled scientific setup instructions missing');
   if(await page.locator('iframe').count())throw new Error('Local manual loaded a remote frame');
  }
  if(path==='/system'){
   await page.getByText(/Updates are managed by the SCI distribution/).waitFor();
   const version=await page.evaluate(async()=>{
    const r=await fetch('/api/plugins/boltzmann/distribution/update/check',{headers:{'X-Hermes-Session-Token':window.__HERMES_SESSION_TOKEN__}});
    if(!r.ok)throw new Error('Distribution status unavailable');return r.json();
   });
   const runtime=await page.evaluate(async()=>{
    const r=await fetch('/api/system/stats',{headers:{'X-Hermes-Session-Token':window.__HERMES_SESSION_TOKEN__}});
    if(!r.ok)throw new Error('Native runtime version unavailable');return r.json();
   });
   await page.getByText('Hermes v'+runtime.hermes_version,{exact:true}).waitFor();
   if(!(await page.locator('body').innerText()).includes('v'+version.current_version))throw new Error('SCI distribution version missing');
   if(await page.getByRole('button',{name:'Update now',exact:true}).count())throw new Error('In-place update offered for a sealed distribution');
  }
  const body=await page.locator('body').innerText();
  pages.push({path,title:await page.title(),body_text_length:body.length});
  if(body.length<80 || /Unexpected Application Error|Minified React error/.test(body))throw new Error('Page failed to render: '+path);
 }
 for(const item of [...new Map(failed.map(r=>[r.path+':'+r.status,r])).values()]){
  if(item.status!==503 || !item.path.startsWith('/api/sessions'))continue;
  const deadline=Date.now()+30000;let status;
  do{
   status=await page.evaluate(async path=>(await fetch(path,{headers:{'X-Hermes-Session-Token':window.__HERMES_SESSION_TOKEN__}})).status,item.path);
   if(status===200){recovered.push(item.path);break;}
   await page.waitForTimeout(500);
  }while(Date.now()<deadline);
 }
 const unresolved=failed.filter(r=>!recovered.includes(r.path));
 result={passed:errors.length===0 && unresolved.length===0,origin,pages,errors,failed:unresolved,
  startup_recovered:recovered,blocked,files_audit_workspace:workspace,credentials_entered:false,
  model_requests_submitted:0,scientific_jobs_submitted:0};
 await page.screenshot({path:evidence+'.png',fullPage:true});
}catch(error){result={passed:false,origin,pages,errors,failed,blocked,error:String(error)};}
finally{await browser.close();}
await writeFile(evidence+'.json',JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result,null,2));
if(!result.passed)process.exitCode=1;
