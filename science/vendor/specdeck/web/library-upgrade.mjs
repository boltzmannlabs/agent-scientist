export const needsReportUpgrade = problem => problem.code === 'report_upgrade_required';
export function libraryUpgradeMessage({library_notice,unavailable_reports=[]}={}) {
  const count=unavailable_reports.filter(needsReportUpgrade).length;
  if(!count&&!library_notice)return null;
  return {title:count?`${count.toLocaleString()} ${count===1?'report was':'reports were'} saved with an older version of SpecDeck`:'This library was saved with an older version of SpecDeck',
    message:'Convert these reports to open them in this version. SpecDeck checks the conversion and saves a backup automatically. Your other reports remain available until conversion starts.',migration:true};
}
export function libraryProblem(error) {
  return {
    library_upgrade_required:{title:'This library was saved with an older version of SpecDeck',message:'Convert the library to save changes. SpecDeck checks the conversion and saves a backup automatically.',migration:true},
    unsupported_organization_format:{title:'Update SpecDeck to open this library',message:'This installation does not support the saved library format. Use a compatible SpecDeck version; do not reset the library.'},
    invalid_organization:{title:'Library recovery required',message:'The folder index could not be read safely. Restore a verified backup before making changes.'},
    library_upgrade_incomplete:{title:'Checking report conversion',message:'Checking whether conversion is running or needs recovery.',migration:true},
  }[error?.code];
}
export function renderLibraryUpgrade(container,value,{convert,recover,retry,busy=false}={}) {
  if(!container)return;
  const signature=JSON.stringify([value,busy,Boolean(convert),Boolean(recover),Boolean(retry)]);
  if(container.dataset.message===signature)return;
  container.dataset.message=signature;container.replaceChildren();container.hidden=!value;
  if(!value)return;
  const el=(tag,text)=>{const node=container.ownerDocument.createElement(tag);node.textContent=text;return node;};
  container.setAttribute('role','status');container.setAttribute('aria-busy',String(busy));
  container.append(el('h2',value.title),el('p',value.message));
  if(value.progress)container.append(el('p',value.progress));
  if(value.backup){const detail=el('details','');detail.append(el('summary','Backup location'),el('p',value.backup));container.append(detail);}
  const action=(label,handler)=>{const button=el('button',label);button.type='button';button.className='small-button';button.disabled=busy;
    button.onclick=async()=>{button.disabled=true;try{await handler();}finally{button.disabled=busy;}};container.append(button);};
  if(value.recovery && recover)action('Recover migration',recover);
  else if(value.migration && convert)action('Convert reports',convert);
  if(retry&&!busy)action('Check again',retry);
}
// One controller is shared by normal library rendering and the blocked screen.
// Poll only while the conversion panel is visible; reopening reads durable status.
export function createMigrationPanel(container,{status,migrate,refresh}) {
  let base=null,job=null,timer=null,visible=false,disposed=false,pending=false,busy=false,generation=0;
  let statusError=null,failures=0,reconciled=null;
  const watching=()=>visible&&!disposed&&(base?.migration||(!base&&job?.status==='running'));
  function render() {
    let value=base;
    if(watching()) {
      if(job?.status==='running')value={title:'Converting saved reports',message:'Your reports are temporarily unavailable while SpecDeck converts them.',progress:(job.stage??'Checking reports')+(job.total?` (${job.completed??0}/${job.total})`:''),backup:job.backup};
      else if(job?.status==='recovery_required')value={title:'Report conversion needs recovery',message:job.message,recovery:true,backup:job.backup};
      else if(job?.status==='failed')value={...base,title:'Reports could not be converted',message:job.message,migration:true,backup:job.backup};
      if(statusError)value={...value,message:'Could not check conversion. SpecDeck will retry shortly.',migration:false,recovery:false};
    }
    renderLibraryUpgrade(container,value,{convert:()=>run('start'),recover:()=>run('recover'),retry:statusError?check:job?.status==='failed'?refresh:undefined,busy:busy||(!statusError&&job?.status==='running')});
  }
  function schedule() {
    if(!timer&&watching()&&(job?.status==='running'||statusError))
      timer=setTimeout(()=>{timer=null;void check();},Math.min(10000,1000*2**Math.min(failures,3)));
  }
  async function accept(value) {
    job=value;statusError=null;failures=0;render();
    if(value.status==='running')reconciled=null;
    if(value.status==='complete') {
      // Reconcile after reconnect too, but do not loop on a completed recovery
      // whose restored reports still legitimately need conversion.
      const key=JSON.stringify(value);
      if(reconciled!==key){reconciled=key;try{await refresh();}catch(error){reconciled=null;throw error;}}
    }
  }
  async function check() {
    if(pending||busy||!watching())return;
    clearTimeout(timer);timer=null;pending=true;const current=generation;
    try {
      const value=await status();
      if(current!==generation||!watching())return;
      await accept(value);
    } catch(error){if(current===generation&&watching()){statusError=error;failures++;render();}}
    finally {
      pending=false;
      // A reopened panel needs its own read after the stale request settles.
      if(current!==generation&&watching())void check();else schedule();
    }
  }
  async function run(action) {
    if(busy||job?.status==='running'||statusError)return;
    busy=true;render();const current=++generation;
    try {const value=await migrate(action);if(current!==generation||!watching())return;await accept(value);}
    catch(error){if(current===generation&&watching()){job={status:'failed',message:error.message};render();}}
    finally{busy=false;if(current===generation)render();
      if(current!==generation&&watching())void check();else schedule();}
  }
  return {
    show(value){if(disposed)return;visible=true;base=value;
      if(value&&!value.migration||!value&&job?.status!=='running') {
        generation++;job=null;statusError=null;failures=0;clearTimeout(timer);timer=null;render();return;
      }
      render();if(watching())void check();},
    hide(){visible=false;generation++;clearTimeout(timer);timer=null;},
    dispose(){disposed=true;this.hide();},
  };
}
