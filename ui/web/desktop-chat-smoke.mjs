import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {evidencePath} from './evidence-paths.mjs';
let browser;
for(let attempt=0;attempt<60;attempt++){
 try {browser=await chromium.connectOverCDP(process.argv[2]);break;}
 catch(error){if(attempt===59)throw error;await new Promise(resolve=>setTimeout(resolve,1000));}
}
const page=browser.contexts()[0].pages()[0],errors=[];
page.on('pageerror',error=>errors.push(error.message));
try {
 const input=page.getByRole('textbox',{name:'Message',exact:true});
 await page.getByText('ready',{exact:true}).waitFor({timeout:60000});
 await input.waitFor({timeout:60000});
 await input.pressSequentially('desktop first question');
 await page.getByRole('button',{name:'Send',exact:true}).click();
 await page.locator('[data-role=assistant]').getByText('SCI_LOCAL_CHAT_OK',{exact:true}).first().waitFor({timeout:60000});
 await page.reload();
 await page.getByText('desktop first question',{exact:true}).first().waitFor({timeout:60000});
 await input.waitFor({timeout:30000});
 await input.pressSequentially('desktop second question');await page.getByRole('button',{name:'Send',exact:true}).click();
 await page.locator('[data-role=assistant]').getByText('SCI_LOCAL_CHAT_OK',{exact:true}).nth(1).waitFor({timeout:60000});
 const scientific=page.getByRole('button',{name:'Scientific workspace',exact:true});
 if(await scientific.count())await scientific.click();
 const search=page.getByPlaceholder('Search scientific tools');
 await search.waitFor({timeout:30000});await search.fill('peptiverse');
 await page.getByText(/Peptiverse \[active\]/).waitFor({timeout:15000});
 assert(!await page.getByRole('button',{name:'Sign in to Boltzmann',exact:true}).isEnabled());
 assert.deepEqual(errors,[]);
 await page.screenshot({path:evidencePath('desktop-chat.png')});
} catch(error){
 await writeFile(evidencePath('desktop-chat-dom.txt'),await page.locator('body').innerText());
 await page.screenshot({path:evidencePath('desktop-chat-failure.png')});
 throw error;
} finally {
 const control=await browser.newBrowserCDPSession();
 await Promise.race([control.send('Browser.close').catch(()=>{}),new Promise(resolve=>setTimeout(resolve,2000))]);
 await browser.close();
}
console.log(JSON.stringify({passed:true,errors}));
