(function () {
  'use strict';
  const SDK=window.__HERMES_PLUGIN_SDK__, React=SDK.React, h=React.createElement;
  function ScientificWorkspace() {
    const [query,setQuery]=React.useState(''),[catalog,setCatalog]=React.useState({tools:[],authorized:false});
    const [error,setError]=React.useState(''),[key,setKey]=React.useState(''),[busy,setBusy]=React.useState(false),[notice,setNotice]=React.useState('');
    const [refresh,setRefresh]=React.useState(0),[account,setAccount]=React.useState(null);
    React.useEffect(()=>{
      const controller=new AbortController();
      SDK.fetchJSON('/api/plugins/boltzmann/catalog?query='+encodeURIComponent(query),{signal:controller.signal}).then(setCatalog).catch(e=>{if(e.name!=='AbortError')setError(e.message)});
      SDK.fetchJSON('/api/plugins/boltzmann/account',{signal:controller.signal}).then(setAccount).catch(e=>{if(e.name!=='AbortError')setError(e.message)});
      return ()=>controller.abort();
    },[query,refresh]);
    async function login(event) {
      event.preventDefault();setBusy(true);setError('');setNotice('');
      try {
        const result=await SDK.fetchJSON('/api/plugins/boltzmann/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({api_key:key})});
        setKey('');
        if(!result.authorized){setError(result.message);return;}
        setNotice(result.message);setRefresh(x=>x+1);
      }catch(e){setError(e.message)}finally{setBusy(false)}
    }
    return h('section',{className:'space-y-4 p-6'},
      h('h1',{className:'text-2xl font-semibold'},'Agent Scientist'),
      h('p',null,catalog.authorized?'Boltzmann is authorized for the selected profile.':'Connect Boltzmann to unlock this profile’s scientific tools and models.'),
      h('a',{href:'https://app.boltzmann.co/home',target:'_blank',rel:'noopener noreferrer',className:'underline'},'Get your Boltzmann API key'),
      h('form',{onSubmit:login,className:'flex gap-2'},
        h('input',{type:'password',autoComplete:'off',value:key,onChange:e=>setKey(e.target.value),placeholder:'Boltzmann API key',className:'rounded border p-2 text-foreground bg-background','aria-label':'Boltzmann API key',disabled:busy}),
        h('button',{type:'submit',disabled:busy||!key.trim(),className:'rounded border px-4'},busy?'Verifying…':'Sign in to Boltzmann')),
      notice?h('pre',{role:'status',className:'whitespace-pre-wrap rounded border border-green-600 p-4'},notice):null,
      account?.available?h('ul',null,account.details.map((line,i)=>h('li',{key:i},String(line)))):null,
      h('p',null,'Start a new conversation after changing tool permissions. Existing conversations retain their prompts and tool snapshots.'),
      h('input',{value:query,onChange:e=>setQuery(e.target.value),placeholder:'Search scientific tools',className:'rounded border p-2 text-foreground bg-background'}),
      error?h('p',{role:'alert'},error):null,
      h('ul',{className:'space-y-2'},catalog.tools.map((tool,i)=>h('li',{key:tool.module+tool.name+i},tool.domain+' → '+tool.module+' → '+tool.name+' ['+tool.status+']'))));
  }
  window.__HERMES_PLUGINS__.register('boltzmann',ScientificWorkspace);
})();
