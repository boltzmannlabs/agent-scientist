// The UI owns no filesystem paths. Jobs are bound to one library and survive
// closing its tab or MCP connection. The existing engine owns data recovery.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {fork} from 'node:child_process';
import {acquireSessionLock,recoverMigrationGuard} from './session-lock.mjs';
import {readRegularFile} from './file-input.mjs';
import {UPGRADE_MARKER} from './upgrade-state.mjs';
const JOB='.migration-job.json';
export async function readJob(root) {
  try {
    root=await fs.realpath(root);
    let raw;
    for(let attempt=0;;attempt++) {
      try {raw=await readRegularFile(path.join(root,JOB),{encoding:'utf8',maxBytes:65536});break;}
      catch(error) {
        // Status is atomically replaced during progress; retry a racing snapshot.
        if(attempt>=4||!/^File: file changed (before|during) import$/.test(error.message))throw error;
      }
    }
    let job;
    try {job=JSON.parse(raw);}
    catch {throw Object.assign(Error('Invalid migration status file.'),{code:'invalid_migration_status'});}
    if(!job || job.version!==1 || !['running','complete','failed','recovery_required'].includes(job.status) ||
       !Number.isSafeInteger(job.pid) || job.pid<=0 || typeof job.token!=='string')throw Object.assign(Error('Invalid migration status file.'),{code:'invalid_migration_status'});
    return job;
  } catch(error) {if(error.code==='ENOENT')return null;throw error;}
}
export async function writeJob(root,job) {
  const target=path.join(root,JOB),temporary=target+'.'+crypto.randomUUID()+'.tmp';
  try {await fs.writeFile(temporary,JSON.stringify(job),{flag:'wx',mode:0o600});await fs.rename(temporary,target);}
  finally {await fs.rm(temporary,{force:true});}
}
function alive(pid) {
  try {process.kill(pid,0);return true;}
  catch(error){if(error.code==='ESRCH')return false;throw error;}
}
async function gated(root) {
  try {await fs.lstat(path.join(root,UPGRADE_MARKER));return true;}
  catch(error){if(error.code==='ENOENT')return false;throw error;}
}
const publicStatus=job=>Object.fromEntries(['status','stage','completed','total','backup','message'].filter(k=>job[k]!==undefined).map(k=>[k,job[k]]));
// Progress is advisory. A malformed record must not hide the durable recovery
// marker; filesystem/access errors still fail closed. Engine locks serialize a
// recovery with any worker whose progress record was lost.
async function statusJob(root) {
  try {return await readJob(root);}
  catch(error){if(error.code==='invalid_migration_status')return null;throw error;}
}
export async function migrationStatus(root) {
  const job=await statusJob(root);
  if(job?.status==='running' && alive(job.pid))return publicStatus(job);
  if(await gated(root)) {
    // A lost progress record does not mean the library-lock owner has exited.
    if(!job) {
      try {
        const owner=await readRegularFile(path.join(await fs.realpath(root),'server.lock'),{encoding:'utf8',maxBytes:128});
        const pid=Number(owner);
        if(Number.isSafeInteger(pid)&&pid>0&&alive(pid))
          return {status:'running',stage:'Waiting for the current library operation'};
      } catch(error){if(error.code!=='ENOENT')throw error;}
    }
    return {status:'recovery_required',backup:job?.backup,message:'Conversion was interrupted. Recover the saved reports before trying again.'};
  }
  if(job?.status==='running')return {status:'failed',backup:job.backup,message:'Conversion stopped before completing. You can try again.'};
  return job?publicStatus(job):{status:'idle'};
}
export async function startMigration(root,action) {
  if(!['start','recover'].includes(action))throw Error('Unknown migration action');
  root=await fs.realpath(root);
  const control=path.join(root,'.migration-control');
  await fs.mkdir(control,{recursive:true,mode:0o700});
  let release;
  // Only the short launch handshake holds this lock, never the conversion.
  for(let attempt=0;!release;attempt++) {
    try {release=await acquireSessionLock(control,{recoverInterrupted:true});}
    catch(error){if(error.code!=='viewer_state_locked'||attempt>=100)throw error;await new Promise(r=>setTimeout(r,20));}
  }
  try {
    const state=await migrationStatus(root);
    const previous=await statusJob(root);
    const owners=new Set(previous?[previous.pid]:[]);
    if(state.status==='recovery_required') {
      // Advisory progress may be lost. The durable marker retains the worker
      // identity needed to recover its interrupted report-lock acquisition.
      const marker=JSON.parse(await readRegularFile(path.join(root,UPGRADE_MARKER),{encoding:'utf8',maxBytes:65536}));
      if(Number.isSafeInteger(marker.pid)&&marker.pid>0)owners.add(marker.pid);
    }
    for(const pid of owners)if(!alive(pid)) {
      await recoverMigrationGuard(root,pid);
      for(const id of (await fs.readdir(root)).filter(id=>/^[a-f0-9]{24}$/.test(id)))
        await recoverMigrationGuard(path.join(root,id),pid);
    }
    if(state.status==='running')return state;
    if(action==='start' && state.status==='recovery_required')return state;
    if(action==='recover' && !await gated(root))return state;
    const backups=path.join(path.dirname(root),path.basename(root)+'-migration-backups');
    await fs.mkdir(backups,{recursive:true,mode:0o700});
    const backup=action==='start'?path.join(backups,new Date().toISOString().replaceAll(':','-')+'-'+crypto.randomUUID()):state.backup;
    const child=fork(new URL('./migration-worker.mjs',import.meta.url),[],{detached:true,stdio:['ignore','ignore','ignore','ipc'],execArgv:[]});
    // IPC prevents a worker whose parent dies before recording its PID from
    // starting an untracked conversion. No shell or user-provided command.
    await new Promise((resolve,reject)=>{child.once('spawn',resolve);child.once('error',reject);});
    const job={version:1,token:crypto.randomUUID(),pid:child.pid,status:'running',stage:action==='recover'?'Recovering reports':'Waiting for current operations',backup};
    try {
      await writeJob(root,job);
      // Sending only confirms a pipe write. Wait until the worker has installed
      // its disconnect handler and accepted the job before closing IPC.
      await new Promise((resolve,reject)=>{
        const timeout=setTimeout(()=>finish(Error('Conversion worker did not acknowledge startup.')),10000);
        const message=value=>{if(value?.ready===job.token)finish();};
        const exited=()=>finish(Error('Conversion worker exited during startup.'));
        const failed=error=>finish(error);
        function finish(error){clearTimeout(timeout);child.off('message',message);child.off('exit',exited);child.off('error',failed);error?reject(error):resolve();}
        child.on('message',message);child.once('exit',exited);child.once('error',failed);
        child.send({root,action,job},error=>{if(error)finish(error);});
      });
      child.disconnect();child.unref();
    } catch(error){child.kill();throw error;}
    return publicStatus(job);
  } finally {await release();}
}
