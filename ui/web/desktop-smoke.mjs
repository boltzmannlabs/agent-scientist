import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {evidencePath} from './evidence-paths.mjs';
const browser=await chromium.connectOverCDP(process.argv[2]||'http://127.0.0.1:19361');
const results=[],errors=[];
try {
 const pages=browser.contexts().flatMap(context=>context.pages());
 assert(pages.length>0,'No native desktop window was available.');
 for(const page of pages){
  page.on('pageerror',error=>errors.push(error.message));
  await page.getByRole('heading',{name:'Boltzmann login',exact:true}).waitFor({timeout:60000});
  assert.equal(await page.title(),'Agent Scientist');
  assert.equal(await page.getByRole('heading',{name:'Boltzmann login',exact:true}).locator('..').getByLabel('Boltzmann API key',{exact:true}).getAttribute('type'),'password');
  assert.equal(await page.getByRole('link',{name:'Log in to the Boltzmann platform to get your API key'}).getAttribute('href'),'https://app.boltzmann.co/home');
  const body=await page.locator('body').innerText();
  assert(!body.includes('setup.status reports configured'),'False credential-readiness warning');
  await page.screenshot({path:evidencePath('desktop-live.png')});
  await page.getByRole('button',{name:'Choose another model provider',exact:true}).click();
  await page.waitForTimeout(1000);
  const providers=await page.locator('body').innerText();
  assert.match(providers,/OpenAI|Codex|provider/i);
  results.push({url:page.url(),title:await page.title(),body,nativeProvidersAccessible:true});
  await page.reload();
  await page.getByRole('heading',{name:'Boltzmann login',exact:true}).waitFor({timeout:60000});
 }
 assert.deepEqual(errors,[]);
 await writeFile(evidencePath('desktop-smoke.json'),JSON.stringify({passed:true,results,errors},null,2));
 console.log(JSON.stringify({passed:true,windows:results.length,errors}));
} finally {await browser.close()}
