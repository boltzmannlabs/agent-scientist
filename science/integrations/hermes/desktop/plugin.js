import { host } from '@hermes/plugin-sdk';
import { jsx, jsxs } from 'react/jsx-runtime';
import { useState, useEffect } from 'react';

function ScientificPane() {
  const [query,setQuery]=useState(''),[catalog,setCatalog]=useState({authorized:false,tools:[]});
  const [key,setKey]=useState(''),[notice,setNotice]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false),[refresh,setRefresh]=useState(0);
  useEffect(()=>{
    let active=true;
    host.request('plugin.boltzmann.catalog.get',{query}).then(result=>{if(active)setCatalog(result)}).catch(error=>{if(active)setError(error.message)});
    return ()=>{active=false};
  },[query,refresh]);
  async function login(event) {
    event.preventDefault();setBusy(true);setError('');setNotice('');
    try {
      const result=await host.request('plugin.boltzmann.login',{api_key:key});
      setKey('');
      if(!result.authorized){setError(result.message);return;}
      setNotice(result.message);setRefresh(x=>x+1);
    }catch(error){setError(error.message)}finally{setBusy(false)}
  }
  return jsxs('section',{className:'flex flex-col gap-3 p-4 text-sm overflow-auto',children:[
    jsx('h2',{className:'font-semibold',children:'Agent Scientist · Boltzmann Labs'}),
    jsx('p',{children:catalog.authorized?'Boltzmann is authorized for this profile.':'Connect this profile to use Boltzmann scientific tools and models.'}),
    jsx('a',{href:'https://app.boltzmann.co/home',target:'_blank',rel:'noopener noreferrer',className:'underline',children:'Get your Boltzmann API key'}),
    jsxs('form',{onSubmit:login,className:'flex flex-col gap-2',children:[
      jsx('input',{type:'password',value:key,autoComplete:'off',onChange:event=>setKey(event.target.value),placeholder:'Boltzmann API key',disabled:busy,className:'border rounded p-2 bg-transparent','aria-label':'Boltzmann API key'}),
      jsx('button',{type:'submit',disabled:busy||!key.trim(),className:'border rounded p-2',children:busy?'Verifying…':'Sign in to Boltzmann'})]}),
    notice?jsx('pre',{className:'whitespace-pre-wrap rounded border p-3',role:'status',children:notice}):null,
    error?jsx('p',{role:'alert',children:error}):null,
    jsx('p',{children:'Start a new conversation after changing tools. Existing prompts, histories and tool caches are preserved.'}),
    jsx('input',{value:query,onChange:event=>setQuery(event.target.value),placeholder:'Search scientific tools',className:'border rounded p-2 bg-transparent'}),
    ...catalog.tools.map((tool,index)=>jsx('p',{children:tool.domain+' → '+tool.module+' → '+tool.name+' ['+tool.status+']'},index))
  ]});
}
function SciOnboarding({context,fallback,onReady}) {
  const [other,setOther]=useState(false),[key,setKey]=useState(''),[notice,setNotice]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  if(other)return fallback;
  async function submit(event) {
    event.preventDefault();setBusy(true);setError('');setNotice('');
    try {
      const result=await context.requestGateway('plugin.boltzmann.login',{api_key:key});
      setKey('');
      if(!result.authorized){setError(result.message);return;}
      setNotice(result.message);
    }catch(error){setError(error.message)}finally{setBusy(false)}
  }
  return jsxs('section',{className:'grid gap-3',children:[
    jsx('h2',{className:'font-semibold text-lg',children:'Boltzmann login'}),
    jsx('a',{href:'https://app.boltzmann.co/home',target:'_blank',rel:'noopener noreferrer',className:'underline',children:'Log in to the Boltzmann platform to get your API key'}),
    jsxs('form',{onSubmit:submit,className:'grid gap-2',children:[
      jsx('input',{type:'password',autoComplete:'off',value:key,onChange:event=>setKey(event.target.value),'aria-label':'Boltzmann API key',placeholder:'Boltzmann API key',className:'border rounded p-2 bg-transparent'}),
      jsx('button',{type:'submit',disabled:busy||!key.trim(),className:'border rounded p-2',children:busy?'Verifying…':'Authenticate with Boltzmann'})]}),
    error?jsx('p',{role:'alert',children:error}):null,
    notice?jsxs('div',{children:[jsx('pre',{role:'status',className:'whitespace-pre-wrap border rounded p-3',children:notice}),jsx('button',{type:'button',onClick:()=>void onReady(),className:'border rounded p-2',children:'Continue with Boltzmann models'})]}):null,
    jsx('button',{type:'button',onClick:()=>setOther(true),className:'underline',children:'Choose another model provider'})]});
}
export default {id:'boltzmann',name:'Agent Scientist',register(ctx){
 ctx.register({id:'scientific-workspace',area:'routes',title:'Scientific workspace',data:{path:'/scientific'},render:()=>jsx(ScientificPane,{})});
 ctx.register({id:'scientific-nav',area:'sidebar.nav',data:{path:'/scientific',label:'Scientific workspace',codicon:'beaker'}});
 ctx.register({id:'sci-onboarding',area:'onboarding.provider',order:-100,data:{Provider:SciOnboarding,Header:()=>jsx('h1',{className:'p-5 text-xl font-semibold',children:'Welcome to Agent Scientist · Boltzmann Labs'})}});
}};
