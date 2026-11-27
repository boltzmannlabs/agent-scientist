import { chromium } from 'playwright';
import { writeFile } from 'node:fs/promises';
import { evidencePath } from './evidence-paths.mjs';
const browser=await chromium.launch({headless:true});
const page=await browser.newPage({viewport:{width:1440,height:1000}});
const errors=[],failed=[],startupRecovered=[];
page.on('pageerror',error=>errors.push(error.message));
page.on('response',r=>{if(r.status()>=400 && r.url().includes('/api/'))failed.push({path:new URL(r.url()).pathname,status:r.status(),beforeChat:!results.some(row=>row.path==='/chat')})});
const origin=process.argv[2]||'http://127.0.0.1:19363';
const paths=['/','/chat','/profiles','/profiles/new','/models','/skills','/sessions','/boltzmann','/science'];
const results=[];
try {
 for(const path of paths){
  await page.goto(origin+path);await page.waitForTimeout(1800);
  const skip=page.getByRole('button',{name:/Skip intro/});if(await skip.isVisible())await skip.click();
  if(path==='/chat'){
   const field=page.getByRole('textbox',{name:'Message Agent Scientist',exact:true});
   await field.fill('Reply with the controlled browser marker.');
   await page.getByRole('button',{name:'Send message',exact:true}).click();
   await page.getByLabel('Conversation',{exact:true}).getByText('SCI_LOCAL_CHAT_OK',{exact:true}).waitFor({timeout:60000});
   await field.fill('/side');
   await page.getByRole('button',{name:'Send message',exact:true}).click();
   await page.getByRole('button',{name:'Switch to main conversation',exact:true}).waitFor();
   const sideField=page.getByRole('textbox',{name:'Message Agent Scientist',exact:true});
   await sideField.fill('Reply with the side browser marker.');
   await page.getByRole('button',{name:'Send message',exact:true}).click();
   await page.locator('.chat-side-surface').getByText('SCI_LOCAL_CHAT_OK',{exact:true}).last().waitFor({timeout:60000});
   await page.keyboard.press('Control+/');
   await page.getByRole('button',{name:'Switch to side conversation',exact:true}).waitFor();
   startupRecovered.push('real-independent-side-chat-and-keyboard-toggle');

  }
  if(path==='/profiles/new'){
   const name='browser-profile-'+Date.now();
   await page.getByLabel('Science profile name',{exact:true}).fill('INVALID NAME');
   if(await page.getByRole('button',{name:'Continue',exact:true}).isEnabled())throw new Error('Invalid profile name allowed');
   await page.getByLabel('Science profile name',{exact:true}).fill(name);
   await page.getByRole('button',{name:'Continue',exact:true}).click();
   await page.getByRole('textbox',{name:'Filter science skills'}).fill('biopython');
   await page.locator('label').filter({hasText:'biopython'}).getByRole('checkbox').first().check();
   await page.getByRole('button',{name:'Continue',exact:true}).click();
   await page.getByRole('button',{name:'Continue',exact:true}).click();
   await page.getByRole('button',{name:'HTTPS URL',exact:true}).click();
   await page.getByLabel('Public HTTPS URL',{exact:true}).fill('https://www.rcsb.org/structure/4MB8');
   await page.getByRole('button',{name:'Add source',exact:true}).click();
   await page.getByRole('button',{name:'Continue',exact:true}).click();
   await page.getByRole('button',{name:'Create profile',exact:true}).click();
   await page.getByRole('heading',{name:'Science profile created',exact:true}).waitFor({timeout:30000});
   await page.getByText(name+' is ready.',{exact:true}).waitFor();
   await page.getByRole('button',{name:'Stay in current profile',exact:true}).click();
   await page.getByText(name,{exact:true}).first().waitFor();
   startupRecovered.push('science-profile-builder:'+name);
  }
  if(path==='/science'){
   await page.getByRole('heading',{name:'Agent Scientist',exact:true}).waitFor({timeout:15000});
   // Controlled UI error only: no key goes to an authentication service.
   await page.route('**/api/plugins/boltzmann/login*',route=>route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({authorized:false,message:'Controlled replacement key rejected'})}));
   const key=page.getByLabel('Boltzmann API key',{exact:true});
   await key.fill('fixture-rejected');
   await page.getByRole('button',{name:'Sign in to Boltzmann',exact:true}).click();
   await page.getByRole('alert').filter({hasText:'Controlled replacement key rejected'}).waitFor();
   if(await key.inputValue())throw new Error('Rejected key remained in the input');
   if(await page.getByRole('status').filter({hasText:'Controlled replacement key rejected'}).count())throw new Error('Rejected login presented as success');
   startupRecovered.push('rejected-login-is-error-not-success');
  }
  results.push({path,title:await page.title(),body:(await page.locator('body').innerText()).slice(0,1800)});
 }
 for(const item of [...new Map(failed.map(row=>[row.path,row])).values()]){
  if(item.status!==503||!item.beforeChat)continue;
  const status=await page.evaluate(async path=>(await fetch(path,{headers:{'X-Hermes-Session-Token':window.__HERMES_SESSION_TOKEN__}})).status,item.path);
  if(status===200)startupRecovered.push(item.path);
 }
 const unresolved=failed.filter(item=>!startupRecovered.includes(item.path));
 await page.screenshot({path:evidencePath('browser-science.png'),fullPage:true});
 await writeFile(evidencePath('browser-smoke.json'),JSON.stringify({results,errors,failed:unresolved,startupRecovered},null,2));
 if(errors.length||unresolved.length)throw new Error(JSON.stringify({errors,unresolved}));
 console.log(JSON.stringify({paths:results.map(r=>r.path),errors,startupRecovered,failed:[...new Map(unresolved.map(x=>[x.path+':'+x.status,x])).values()]},null,2));
}catch(error){await page.screenshot({path:evidencePath('browser-failure.png'),fullPage:true});await writeFile(evidencePath('browser-failure.json'),JSON.stringify({error:String(error),results,errors,failed,html:await page.locator('body').innerText()},null,2));throw error;}finally{await browser.close()}
