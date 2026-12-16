// Stable connection dispatch: follow the installed user plugin, never a cache scan.
import fs from 'node:fs/promises';
import path from 'node:path';
import {spawn} from 'node:child_process';
import {pathToFileURL} from 'node:url';
export async function resolveInstalled(profile) {
  const registry=JSON.parse(await fs.readFile(path.join(profile,'plugins/installed_plugins.json'),'utf8'));
  const entries=(registry.plugins?.['specdeck@specdeck'] || []).filter(p=>p.scope==='user');
  if(entries.length!==1) throw Error('SpecDeck needs one user installation in this Claude profile. Run SpecDeck setup again.');
  let root=entries[0].installPath;
  // Claude loads explicitly local development marketplaces in place.
  const markets=JSON.parse(await fs.readFile(path.join(profile,'plugins/known_marketplaces.json'),'utf8').catch(e=>{if(e.code==='ENOENT')return '{}';throw e;}));
  const local=markets.specdeck?.source;
  if(local?.source==='directory') {
    if(!path.isAbsolute(local.path || '')) throw Error('Invalid local SpecDeck marketplace path.');
    const manifest=JSON.parse(await fs.readFile(path.join(local.path,'.claude-plugin/marketplace.json'),'utf8'));
    const source=manifest.plugins?.find(p=>p.name==='specdeck')?.source;
    if(typeof source!=='string' || !source.startsWith('./') || path.relative(local.path,path.resolve(local.path,source)).startsWith('..')) throw Error('Invalid local SpecDeck plugin path.');
    root=path.resolve(local.path,source);
  }
  if(typeof root!=='string' || !path.isAbsolute(root)) throw Error('Claude returned an invalid SpecDeck installation path.');
  const identity=JSON.parse(await fs.readFile(path.join(root,'.claude-plugin/plugin.json'),'utf8'));
  if(identity.name!=='specdeck') throw Error('The installed plugin is not SpecDeck.');
  const settings=JSON.parse(await fs.readFile(path.join(profile,'settings.json'),'utf8').catch(e=>{if(e.code==='ENOENT')return '{}';throw e;}));
  if(settings.enabledPlugins?.['specdeck@specdeck']===false) throw Error('SpecDeck is disabled in this Claude profile.');
  return root;
}
if(process.argv[1] && import.meta.url===pathToFileURL(await fs.realpath(process.argv[1])).href) {
  try {
    const {profile,nodeHome}=JSON.parse(await fs.readFile(new URL('./profile.json',import.meta.url),'utf8'));
    const root=await resolveInstalled(profile);
    const launcher=path.join(root,'scripts',process.platform==='win32'?'launch-node.cmd':'launch-node');
    const entry=path.join(root,'hosts/claude/launch.mjs');
    await fs.access(launcher);await fs.access(entry);
    const windows=process.platform==='win32';
    const child=spawn(windows?path.join(process.env.SystemRoot,'System32/cmd.exe'):'/bin/sh',
      windows?['/d','/s','/c','""'+launcher+'" "'+entry+'""']:[launcher,entry],
      {stdio:'inherit',windowsVerbatimArguments:windows,env:{...process.env,SPECDECK_NODE_HOME:nodeHome}});
    const signals=['SIGTERM','SIGINT'];
    for(const signal of signals) process.on(signal,()=>child.kill(signal));
    child.on('error',e=>{console.error('SpecDeck: '+e.message);process.exitCode=1;});
    child.on('exit',(code,signal)=>{process.exitCode=code ?? (signal?1:0);});
  } catch(error) {console.error('SpecDeck connection: '+error.message+' Run SpecDeck setup again if needed.');process.exitCode=1;}
}
