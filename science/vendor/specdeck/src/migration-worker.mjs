import {migrateLibrary,recoverLibrary} from './library-migration.mjs';
import {writeJob} from './migration-job.mjs';
import {assertNoUpgrade} from './upgrade-state.mjs';
let started=false;
process.on('disconnect',()=>{if(!started)process.exit(0);});
process.once('message',async ({root,action,job})=>{
  started=true;
  if(process.connected)process.send({ready:job.token},()=>{});
  const update=async values=>{Object.assign(job,values);await writeJob(root,job);};
  try {
    const result=action==='recover'
      ?await recoverLibrary({library:root,coordinated:true})
      :await migrateLibrary({library:root,backup:job.backup,coordinated:true,progress:update});
    await update({status:'complete',stage:action==='recover'?'Recovery complete':'Conversion complete',backup:result.backup,
      message:action==='recover'?'Recovery finished. You can try converting the reports again.':'Your reports are ready to open.'});
  } catch(error) {
    let recovery=false;
    try {await assertNoUpgrade(root);}catch(e){recovery=e.code==='library_upgrade_incomplete';}
    await update({status:recovery?'recovery_required':'failed',message:error.code==='viewer_state_locked'
      ?'Another SpecDeck operation is still using the library. Wait for it to finish, then try again.':error.message}).catch(()=>{});
  }
});
