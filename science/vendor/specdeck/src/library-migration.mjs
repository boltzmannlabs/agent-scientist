import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {isDeepStrictEqual} from 'node:util';
import {acquireSessionLock} from './session-lock.mjs';
import {assertNoUpgrade,UPGRADE_MARKER} from './upgrade-state.mjs';
import {convertReport,convertOrganization} from './data-migrations.mjs';
import {readRegularFile} from './file-input.mjs';
import {loadDocument, storedReportRevision} from './package.mjs';
import {report as reportSchema} from './report-schema-bundle.mjs';
import {ObjectStore, isBlobRef} from './blob-store.mjs';
import {checkedReportBlobs} from './report-storage.mjs';
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const within = (parent, child) => child === parent || child.startsWith(parent + path.sep);
export async function migrateLibrary({library, backup, offline = false, coordinated = false, progress = async()=>{}}) {
  if (!offline && !coordinated) throw new Error('Stop every SpecDeck connection, then explicitly pass --offline. A short file lock cannot stop old idle processes from writing later.');
  if (!path.isAbsolute(library ?? '') || !path.isAbsolute(backup ?? '')) throw new Error('Library and backup paths must be absolute.');
  library = await fs.realpath(library);
  backup = path.join(await fs.realpath(path.dirname(backup)), path.basename(backup));
  if (within(library, backup) || within(backup, library)) throw new Error('Backup must be separate from the library.');
  const release = await migrationLock(library,coordinated);
  let checking=false;
  try {
    await assertNoUpgrade(library);
    const names = await fs.readdir(library);
    if (names.some(name => name.startsWith('.deleting-')))
      throw new Error('A pending report deletion needs recovery before conversion. Reopen the library and try again.');
    await fs.mkdir(backup, {mode:0o700}); // Never reuse/overwrite a backup.
    await syncDirectory(path.dirname(backup));
    // Block new readers before preflight; existing readers drain under report locks.
    // This phase never changes authoritative files and can be safely abandoned.
    await atomic(path.join(library,UPGRADE_MARKER),{version:1,backup,phase:'checking',pid:process.pid});
    checking=true;
    const ids=names.filter(name => /^[a-f0-9]{24}$/.test(name)).sort();
    await progress({stage:'Checking reports and saving backup',completed:0,total:ids.length,backup});
    const plan = [], store = new ObjectStore(path.join(library, 'objects'));
    const stage = async (relative, before, after) => {
      if (before === after) return;
      const saved = path.join(backup, relative);
      await fs.mkdir(path.dirname(saved), {recursive:true, mode:0o700});
      await syncDirectory(backup);
      await writeNew(saved, before);
      await writeNew(saved + '.next', after);
      plan.push({relative, before:hash(before), after:hash(after)});
    };
    let organization;
    try {organization = await readRegularFile(path.join(library, 'organization.json'), {encoding:'utf8'});}
    catch (error) {if (error.code !== 'ENOENT') throw error;}
    if (organization !== undefined) {
      const doc = JSON.parse(organization);
      const next = convertOrganization(doc);
      if (!isDeepStrictEqual(doc, next)) await stage('organization.json', organization, JSON.stringify(next));
    }
    const reports = [];
    // Preflight all reports and back up all changed metadata before publishing any.
    for (const id of ids) {
      const dir = path.join(library, id);
      const entry = await fs.lstat(dir);
      if (!entry.isDirectory() || entry.isSymbolicLink()) throw new Error('Expected a regular report directory: ' + id);
      const unlock = await migrationLock(dir,coordinated);
      try {
        const raw = await readRegularFile(path.join(dir, 'current.json'), {encoding:'utf8'}), doc = JSON.parse(raw), next = convertReport(doc);
        reportSchema.parse(next);
        const refs = checkedReportBlobs(next);
        const managed = (next.datasets ?? []).every(d => d.kind === 'table' || Object.values(d.data).every(isBlobRef)) && (next.assets ?? []).every(a => a.blob);
        if (refs.size && !managed) throw new Error('Mixed managed and external data requires a separate storage conversion: ' + id);
        // Managed objects are verified in bounded reads. No source files are rewritten.
        for (const blob of refs) store.verify(blob);
        const pkg = await loadDocument(next, {base:dir, ...(managed ? {store} : {})});
        const revision = storedReportRevision(next) ?? pkg.revision;
        if (!isDeepStrictEqual(doc, next)) {
          await stage(path.join(id,'current.json'), raw, JSON.stringify(next));
          // info.json is a derived index, but keep its old bytes for exact rollback.
          const infoFile = path.join(dir, 'info.json');
          const infoRaw = await readRegularFile(infoFile, {encoding:'utf8'}), info = JSON.parse(infoRaw);
          if (info.report_id !== id || info.id !== doc.id) throw new Error('Report index identity mismatch: ' + id);
          await stage(path.join(id,'info.json'), infoRaw, JSON.stringify({...info, revision}));
        }
        reports.push({report_id:id, status:isDeepStrictEqual(doc,next)?'unchanged':'migrated', revision});
        store.clear();
        await progress({stage:'Checking reports and saving backup',completed:reports.length,total:ids.length,backup});
      } finally {await unlock();}
    }
    const journal = {version:1,status:'prepared', library, reports, files:plan};
    const journalFile = path.join(backup,'migration.json');
    await atomic(journalFile,journal);
    // Recheck every source against its backup before the first authoritative write.
    for (const item of plan) if (hash(await fs.readFile(path.join(library,item.relative))) !== item.before)
      throw new Error('Saved metadata changed during migration: ' + item.relative);
    // The complete, durable journal precedes the publication phase.
    await atomic(path.join(library,UPGRADE_MARKER),{version:1,backup,phase:'publishing',pid:process.pid});
    checking=false;
    await progress({stage:'Converting reports',completed:0,total:plan.length,backup});
    const applied = [];
    try {
      for (const item of plan) {
        // atomic() may throw during cleanup after its rename has succeeded.
        // Include the attempted file in rollback even in that case.
        applied.push(item);
        const unlock = item.relative === 'organization.json' ? async()=>{} : await migrationLock(path.dirname(path.join(library,item.relative)),coordinated);
        try {
          const next=await readRegularFile(path.join(backup,item.relative)+'.next');
          if(hash(next)!==item.after)throw new Error('Staged metadata changed: '+item.relative);
          await replaceBytes(path.join(library,item.relative),next);
        }
        finally {await unlock();}
        await progress({stage:'Converting reports',completed:applied.length,total:plan.length,backup});
      }
    } catch (error) {
      // Normal failures roll back changed metadata; a process crash leaves the
      // journal and all original bytes available for explicit offline recovery.
      const failures=[];
      for (const item of applied.reverse()) try {
        const original=await readRegularFile(path.join(backup,item.relative));
        if(hash(original)!==item.before)throw new Error('Backup checksum mismatch: '+item.relative);
        await replaceBytes(path.join(library,item.relative),original);
      } catch (rollback) {failures.push(rollback.message);}
      journal.status=failures.length?'recovery-required':'rolled-back';journal.rollback_errors=failures;
      await atomic(journalFile,journal);
      if(!failures.length)await fs.rm(path.join(library,UPGRADE_MARKER),{force:true});
      throw error;
    }
    // Once committed, cleanup failure must never roll the reports back.
    journal.status='complete';await atomic(journalFile,journal);
    await fs.unlink(path.join(library,UPGRADE_MARKER));await syncDirectory(library);
    return {backup, reports, changed:reports.filter(r=>r.status==='migrated').length};
  } finally {
    try {if(checking)await fs.rm(path.join(library,UPGRADE_MARKER),{force:true});}
    finally {await release();}
  }
}

// Recovery is explicit, offline and checks every file before restoring any.
// Never roll back a library that has accepted edits since the interrupted job.
export async function recoverLibrary({library,offline=false,coordinated=false}) {
  if(!offline&&!coordinated)throw new Error('Stop all SpecDeck connections and pass --offline before recovery.');
  if(!path.isAbsolute(library??''))throw new Error('Library path must be absolute.');
  library=await fs.realpath(library);
  const release=await migrationLock(library,coordinated);
  try {
    const markerFile=path.join(library,UPGRADE_MARKER);
    const marker=JSON.parse(await readRegularFile(markerFile,{encoding:'utf8',maxBytes:65536}));
    if(marker.version!==1||!path.isAbsolute(marker.backup??''))throw new Error('Invalid upgrade marker; manual recovery required.');
    const backup=await fs.realpath(marker.backup);
    if(within(library,backup)||within(backup,library))throw new Error('Recovery backup must be separate from the library.');
    if(marker.phase==='checking') {
      // No authoritative writes are permitted in this phase. Keep any backup.
      await fs.unlink(markerFile);await syncDirectory(library);
      return {backup,status:'recovered',restored:0};
    }
    const journalFile=path.join(backup,'migration.json');
    const journal=JSON.parse(await readRegularFile(journalFile,{encoding:'utf8'}));
    if(journal.version!==1||journal.library!==library||!Array.isArray(journal.files)||
       !['prepared','complete','rolled-back','recovery-required','recovering','recovered'].includes(journal.status))
      throw new Error('Invalid migration journal; manual recovery required.');
    const committed=journal.status==='complete',seen=new Set(),files=[];
    for(const entry of journal.files) {
      if(!entry||typeof entry.relative!=='string'||
         !/^(organization\.json|[a-f0-9]{24}[\\/](current|info)\.json)$/.test(entry.relative)||
         !/^[a-f0-9]{64}$/.test(entry.before)||!/^[a-f0-9]{64}$/.test(entry.after))
        throw new Error('Invalid migration journal entry.');
      const relative=entry.relative.replaceAll('\\',path.sep).replaceAll('/',path.sep);
      if(seen.has(relative))throw new Error('Duplicate migration journal entry.');
      seen.add(relative);
      const original=await readRegularFile(path.join(backup,relative));
      if(hash(original)!==entry.before)throw new Error('Backup checksum mismatch: '+relative);
      const current=await readRegularFile(path.join(library,relative)),stamp=hash(current);
      if(committed?stamp!==entry.after:stamp!==entry.before&&stamp!==entry.after)
        throw new Error('Saved metadata changed after migration; refusing to overwrite: '+relative);
      files.push({relative,before:entry.before});
    }
    if(!committed) {
      journal.status='recovering';await atomic(journalFile,journal);
      // Retain only hashes during preflight; restore one metadata file at a time.
      for(const {relative,before} of files) {
        const original=await readRegularFile(path.join(backup,relative));
        if(hash(original)!==before)throw new Error('Backup checksum mismatch: '+relative);
        const unlock=relative==='organization.json'?async()=>{}:await migrationLock(path.dirname(path.join(library,relative)),coordinated);
        try {await replaceBytes(path.join(library,relative),original);}finally{await unlock();}
      }
      journal.status='recovered';await atomic(journalFile,journal);
    }
    await fs.unlink(markerFile);await syncDirectory(library);
    return {backup,status:committed?'complete':'recovered',restored:committed?0:files.length};
  } finally {await release();}
}

async function syncDirectory(directory) {
  // Windows does not expose portable directory fsync through Node.
  if(process.platform==='win32')return;
  const handle=await fs.open(directory,'r');
  try {await handle.sync();}finally {await handle.close();}
}
async function writeNew(filename,bytes) {
  const handle=await fs.open(filename,'wx',0o600);
  try {await handle.writeFile(bytes);await handle.sync();}finally {await handle.close();}
  await syncDirectory(path.dirname(filename));
}
async function replaceBytes(filename,bytes) {
  const temporary=filename+'.'+crypto.randomUUID()+'.tmp';
  try {await writeNew(temporary,bytes);await fs.rename(temporary,filename);await syncDirectory(path.dirname(filename));}
  finally {await fs.rm(temporary,{force:true});}
}
async function atomic(filename,value) {await replaceBytes(filename,JSON.stringify(value));}

async function migrationLock(directory,wait) {
  const deadline=Date.now()+60000;
  while(true) {
    try {return await acquireSessionLock(directory);}
    catch(error) {
      if(!wait||error.code!=='viewer_state_locked'||Date.now()>=deadline)throw error;
      await new Promise(resolve=>setTimeout(resolve,100));
    }
  }
}
