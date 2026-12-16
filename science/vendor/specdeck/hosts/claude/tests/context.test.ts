import {test, expect} from 'claude-code/testing';

test('counter-free prompt band preserves automatic submission attachment', async ($, on) => {
  let count=3, fail=false, reads=0, composer="Existing question", fills=0;
  on('session.start',()=>({cwd:'/test'}));
  on('session.id',()=>({value:'native-mod-test'}));
  on('command.register',()=>({value:undefined}));
  on('session.messages',()=>({value:[{role:'assistant',text:'',toolUses:[{tool:'mcp__specdeck__open_report',input:{}}]}]}));
  on('ui.render',()=>({type:'Text',props:{},children:['Host band']}));
  on('tool.call',(_$,e)=>{
    if(e.tool!=='mcp__ccd_session__read_widget_context') throw Error('Unexpected tool '+e.tool);
    reads++;
    if(fail) return {deny:'Disconnected'};
    const block=(label:string,value:object)=>({type:'text',text:label+'\n'+JSON.stringify({report_id:'report',view_id:'view',...value})});
    return {result:{content:[block('Last active SpecDeck view',{}),...Array.from({length:count},(_,i)=>block('Diamond '+i,{view_id:i % 2 ? 'other-view' : 'view',selected_annotation_id:'d'+i}))]}};
  });
  on('prompt.read',()=>({value:{text:composer}}));
  on('prompt.fill',(_$,e)=>{composer+=e.text;fills++;return {isFilled:true};});
  on('prompt.submit',(_$,e)=>({text:e.text,context:e.context}));
  on('ui.toast',()=>({value:undefined}));
  await $.session.start({surface:'desktop',isInteractive:true,cwd:'/test'});
  const ui=await $.ui.mount({plugin:'specdeck',surface:'desktop',component:'AbovePrompt',props:{hasSurvey:false,isWorking:false,maxRows:10,bodyColumns:100,scroll:{offset:0,bodyRows:10,totalRows:0},view:{}}});
  expect(await ui.find({type:'Text',text:'SpecDeck'})).toBeDefined();
  expect(reads).toBe(0);
  await ui.press({key:'specdeck-ask-selection'});
  expect(composer).toBe('Existing question\n\nTell me about what I’m viewing in SpecDeck.');
  await ui.press({key:'specdeck-ask-selection'});
  expect(fills).toBe(1);
  expect(reads).toBe(0);
  const diagnostic=await $.command.run({command:'specdeck-context',args:''});
  expect(diagnostic.text).toContain('3 SpecDeck selection(s) in this message snapshot');
  count=5;
  const answer=await $.prompt.submit({text:'Compare these',wait:false,origin:{kind:'composer'}});
  expect(answer.context?.filter(s=>s.startsWith('Diamond')).length).toBe(5);
  expect(answer.context?.filter(s=>s.startsWith('Last active')).length).toBe(1);
  fail=true;
  const failed=await $.prompt.submit({text:'Compare these',wait:false,origin:{kind:'composer'}});
  expect(failed.context?.join('')).toContain('could not attach fresh viewer context');
  expect(failed.context?.join('')).not.toContain('Diamond');
  fail=false;count=2;
  const recovered=await $.prompt.submit({text:'Compare these',wait:false,origin:{kind:'composer'}});
  expect(recovered.context?.filter(s=>s.startsWith('Diamond')).length).toBe(2);
  await ui.unmount();
});


test('native tool rows retain host content with running and completed diamonds', async ($, on) => {
  on('ui.render',()=>({type:'Text',props:{},children:['Native tool controls']}));
  for(const isRunning of [true,false]) {
    const row=await $.ui.mount({plugin:'specdeck',surface:'desktop',component:'ToolUse',props:{tool_use_id:'badge-test',tool:'mcp__specdeck__list_reports',input:{},isRunning,isErrored:false,isInterrupted:false}});
    expect(await row.find({type:'Svg'})).toBeDefined();
    expect(await row.find({type:'Text',text:'Native tool controls'})).toBeDefined();
    await row.unmount();
  }
});
