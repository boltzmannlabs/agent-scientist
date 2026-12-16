// This bridge survives host cache replacement; only the installed plugin provisions runtimes.
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {randomUUID} from 'node:crypto';
export const claudeProfile=()=>process.env.CLAUDE_CONFIG_DIR || path.join(os.homedir(),'.claude');
const quote=s=>"'"+s.replaceAll("'", "'\"'\"'")+"'";
async function publish(file,content) {
  if(await fs.readFile(file,'utf8').catch(e=>{if(e.code==='ENOENT')return null;throw e;})===content)return;
  const temp=file+'.'+randomUUID();
  try {await fs.writeFile(temp,content,{flag:'wx',mode:0o600});await fs.rename(temp,file);}
  finally {await fs.rm(temp,{force:true});}
}
export async function stableEntry({profile=claudeProfile(),env={}}={}) {
  const nodeHome=env.SPECDECK_NODE_HOME || process.env.SPECDECK_NODE_HOME || (process.platform==='darwin'
    ?path.join(os.homedir(),'Library/Application Support/SpecDeck2/node')
    :process.platform==='win32'?path.join(process.env.LOCALAPPDATA,'SpecDeck2/node')
    :path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(),'.local/share'),'SpecDeck2/node'));
  for(const value of [profile,nodeHome,process.execPath])
    if(!path.isAbsolute(value)||/[\r\n\0]/.test(value)) throw Error('Claude setup requires absolute paths without control characters.');
  const dir=path.join(profile,'plugins/data/specdeck-specdeck/connection');
  await fs.mkdir(dir,{recursive:true,mode:0o700});
  await publish(path.join(dir,'resolve-installed.mjs'),await fs.readFile(new URL('./resolve-installed.mjs',import.meta.url),'utf8'));
  await publish(path.join(dir,'profile.json'),JSON.stringify({profile,nodeHome}));
  const shell=`#!/bin/sh
# Use the saved Node only to locate the CURRENT plugin and its runtime launcher.
set -f
node_home=${quote(nodeHome)}
fallback=${quote(process.execPath)}
script_dir=$(CDPATH= cd -- "\${0%/*}" && pwd) || exit 1
selected=
if [ -r "$node_home/selected-node" ]; then IFS= read -r selected < "$node_home/selected-node"; fi
for candidate in "$selected" "$fallback"; do
  case "$candidate" in /*) ;; *) continue ;; esac
  [ -x "$candidate" ] || continue
  "$candidate" -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 22 ? 0 : 1)' >/dev/null 2>&1 || continue
  exec "$candidate" "$script_dir/resolve-installed.mjs"
done
echo 'SpecDeck cannot find its Node runtime. Run SpecDeck setup again.' >&2
exit 1
`;
  await publish(path.join(dir,'launch'),shell);
  // This bootstrap never carries a release pin or downloads a runtime.
  const batch=String.raw`@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "selected="
set "ready="
if exist "${nodeHome.replaceAll('%','%%')}\selected-node" set /p selected=<"${nodeHome.replaceAll('%','%%')}\selected-node"
if defined selected call :try_node
if defined ready goto launch
set "selected=${process.execPath.replaceAll('%','%%')}"
call :try_node
if defined ready goto launch
echo SpecDeck cannot find its Node runtime. Run SpecDeck setup again. 1>&2
exit /b 1
:try_node
if "%selected:~1,2%"==":\" goto absolute_node
if "%selected:~1,2%"==":/" goto absolute_node
if "%selected:~0,2%"=="\\" goto absolute_node
exit /b 1
:absolute_node
if not exist "%selected%" exit /b 1
"%selected%" -e "process.exit(Number(process.versions.node.split('.')[0]) >= 22 ? 0 : 1)" >nul 2>&1
if not errorlevel 1 set "ready=1"
exit /b 0
:launch
"%selected%" "%~dp0resolve-installed.mjs" & exit
`;
  await publish(path.join(dir,'launch.cmd'),batch);
  const windows=process.platform==='win32';
  return {command:windows?path.join(process.env.SystemRoot,'System32/cmd.exe'):'/bin/sh',
    args:windows?['/d','/s','/c','""'+path.join(dir,'launch.cmd')+'""']:[path.join(dir,'launch')],
    env:{...env,SPECDECK_CLAUDE_MANAGED:'1'}};
}
