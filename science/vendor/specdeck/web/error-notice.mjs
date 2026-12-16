// Render only on failure. Keep diagnostic text separate from the normal UI.
export function decodeError(value) {
  if(value?.diagnostic || value?.code && typeof value.code==='string')return value;
  const message=value?.message || String(value);
  const start=message.indexOf('{');
  if(start>=0)try {
    const parsed=JSON.parse(message.slice(start));
    if(typeof parsed.error==='string')return Object.assign(new Error(parsed.error),parsed);
  }catch {}
  return value instanceof Error ? value : new Error(message);
}
export function errorMessage(error, fallback='SpecDeck could not complete this action.') {
  const e=decodeError(error);
  return ({report_upgrade_required:'This report needs upgrading before it can be opened.',
    library_upgrade_required:'The library folder index needs upgrading before changes can be saved.',
    library_upgrade_incomplete:'A library upgrade is in progress or needs recovery.',
    unsupported_report_format:'This report requires a format migration before it can be opened.',
    unsupported_report_schema:'This report uses an unsupported schema. Update SpecDeck or migrate the report.',
    unsupported_organization_format:'This library requires an update or migration before it can be used.',
    invalid_organization:'Library organisation could not be read safely. No changes were made.',
    invalid_report:'This report contains invalid data.',invalid_report_json:'This report could not be read.',
    ENOENT:'A required report file is missing.',report_not_found:'This report is no longer available.',
    EACCES:'SpecDeck cannot access this report.',EPERM:'SpecDeck cannot access this report.',
    viewer_state_locked:'This report is busy. Try again shortly.',
    invalid_viewer_lock:'This report could not be locked for access.',
    ECONNREFUSED:'SpecDeck could not connect.',connection_closed:'SpecDeck disconnected.'})[e.code] || fallback;
}
// Only read adapters may translate a table revision conflict into an update notice.
export function readError(error) {
  const e=decodeError(error);
  if((e.error || e.message)==='Revision conflict; inspect the current report')
    return Object.assign(new Error('Report changed while loading data; refresh the view'),{code:'report_updated'});
  return e;
}
export function isReportUpdate(error) {
  const e=decodeError(error);
  return e.code==='report_updated' || (e.error || e.message)==='Report changed while loading data; refresh the view';
}
export function refreshNotice(error) {
  const e=decodeError(error),message=e.error || e.message;
  if(isReportUpdate(e))return 'Report updated — click to refresh.';
  if(['ECONNREFUSED','connection_closed','ETIMEDOUT'].includes(e.code) ||
      ['Failed to fetch','Load failed','NetworkError when attempting to fetch resource.'].includes(message))
    return 'SpecDeck couldn’t connect — try again.';
  if(e.code==='incomplete_resource' || ['Incomplete SpecDeck resource','Incomplete array chunk'].includes(message) ||
      message?.startsWith('Incomplete array: '))return 'This view couldn’t finish loading — click to refresh.';
  if(e.code==='viewer_state_locked')return 'This report is busy — try again shortly.';
  return null;
}
// Called only after the displayed view has loaded successfully.
export function clearViewNotice(container) {
  container.hidden=true;container.noticeToken=Symbol();
}
export function showErrorNotice(container, error, {message, retry, back, attempts=0}={}) {
  const e=decodeError(error),document=container.ownerDocument;
  container.replaceChildren();container.hidden=false;
  const prompt=refreshNotice(e),updated=isReportUpdate(e);
  container.dataset.noticeKind=updated?'update':prompt?'refresh':'error';
  container.setAttribute('role',prompt?'status':'alert');
  // A later load/error may supersede an outstanding retry.
  const current=Symbol();container.noticeToken=current;
  function action(label,run,className='small-button') {
    const button=document.createElement('button');button.type='button';button.className=className;button.textContent=label;
    button.onclick=async()=>{button.disabled=true;try{
      await run();if(container.noticeToken===current)container.hidden=true;
    }catch(next){if(container.noticeToken===current)showErrorNotice(container,next,{message,retry,back,attempts:attempts+1});}
    finally{button.disabled=false;}};
    container.append(button);
  }
  if(prompt) {
    if(retry)action(prompt,retry,'report-update-refresh');
    else {const heading=document.createElement('div');heading.textContent=prompt.replace(/ — .+$/,'.');container.append(heading);}
    if(attempts<2)return;
  }else {
    const heading=document.createElement('div');heading.textContent=errorMessage(e,message);container.append(heading);
  }
  const diagnostic=e.diagnostic || e.error || e.message;
  if(diagnostic) {
    const details=document.createElement('details'),summary=document.createElement('summary'),text=document.createElement('pre');
    summary.textContent='Technical information';text.textContent=String(diagnostic).slice(0,2000);
    details.append(summary,text);container.append(details);
  }
  if(!prompt && retry)action('Retry',retry);
  if(back)action('Back to library',back);
}
