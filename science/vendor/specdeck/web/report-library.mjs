import {libraryUpgradeMessage,renderLibraryUpgrade,needsReportUpgrade} from './library-upgrade.mjs';
import {showErrorNotice} from './error-notice.mjs';
import {subscribeTheme, thumbnailImage} from './theme.mjs';
const number = value => value.toLocaleString();
export function libraryMilestones({reports, observations}) {
  return {green:observations >= 100, gold:reports >= 100, sparkles:observations >= 10000};
}

export function createReportLibrary(root, {list, open, organize, thumbnail, note, showUpgrade, addToChat, canAddToChat = () => Boolean(addToChat), onError}) {
  const $ = selector => root.querySelector(selector);
  const el = (tag, className, text) => {
    const node=root.ownerDocument.createElement(tag);node.className=className;
    if(text !== undefined)node.textContent=text;
    return node;
  };
  const document=root.ownerDocument;
  let active=false, refreshing=false, refreshTimer, returnScroll=null;
  const search=$('#reportSearch'), more=$('#moreReports'), container=$('#reportList');
  const folder=$('#reportFolder'), sort=$('#reportSort'), dialog=$('#libraryDialog');
  let generation=0, offset=0, timer, folders=[], submission, saving=false, opening=false, renderedReports=[], unavailableSignature=null, refreshFailures=0;
  const query=()=>({query:search.value.trim(),folder:folder.dataset.value,sort:sort.dataset.value});
  const options=(select, values, value)=>{
    select.replaceChildren(...values.map(([id,name])=>{const option=el('option','',name);option.value=id;return option;}));
    select.value=value;
  };
  function exclusiveMenu(details) {
    details.ontoggle=()=>{if(details.open)for(const other of root.querySelectorAll('details[open]'))if(other!==details)other.open=false;};
  }
  function filterOptions(details, values, value) {
    details.dataset.value=value;
    const summary=details.querySelector('summary');
    summary.textContent=values.find(([id])=>id===value)?.[1]??'';
    summary.setAttribute('aria-label',(details===folder?'Folder: ':'Sort reports: ')+summary.textContent);
    details.children[1].replaceChildren(...values.map(([id,name])=>{
      const button=el('button','group-menu-choice',name);button.type='button';
      button.setAttribute('aria-current',String(id===value));
      button.onclick=()=>{
        details.open=false;summary.focus({preventScroll:true});
        if(details.dataset.value===id)return;
        filterOptions(details,values,id);
        void show().catch(onError);
      };
      return button;
    }));
  }
  for(const details of [folder,sort]) {
    exclusiveMenu(details);
    details.onkeydown=event=>{
      if(!['ArrowDown','ArrowUp','Home','End'].includes(event.key))return;
      event.preventDefault();details.open=true;
      const buttons=[...details.querySelectorAll('button')], index=buttons.indexOf(document.activeElement);
      const next=event.key==='Home'?0:event.key==='End'?buttons.length-1
        :event.key==='ArrowDown'?(index+1)%buttons.length:index<0?buttons.length-1:(index-1+buttons.length)%buttons.length;
      buttons[next]?.focus();
    };
  }
  filterOptions(sort,[['updated','Most recent'],['oldest','Oldest first'],['title','Title: A–Z']],sort.dataset.value);
  function edit({title,message='',name,move,confirm='Save',submit}) {
    for(const menu of root.querySelectorAll('details[open]')) menu.open=false;
    $('#libraryDialogTitle').textContent=title;$('#libraryDialogMessage').textContent=message;
    $('#libraryNameLabel').hidden=name===undefined;$('#libraryMoveLabel').hidden=move===undefined;
    $('#libraryName').value=name??'';$('#libraryName').required=name!==undefined;
    options($('#libraryMove'),[['','Unfiled'],...folders.map(f=>[f.id,f.name])],move??'');
    $('#libraryConfirm').textContent=confirm;$('#libraryDialogError').hidden=true;
    submission=submit;dialog.showModal();
    (name!==undefined?$('#libraryName'):move!==undefined?$('#libraryMove'):$('#libraryCancel')).focus();
    if(name!==undefined)$('#libraryName').select();
  }
  $('#libraryCancel').onclick=()=>dialog.close();
  dialog.oncancel=event=>{if(saving)event.preventDefault();};
  $('#libraryForm').onsubmit=async event=>{
    event.preventDefault();if(saving)return;saving=true;
    for(const button of dialog.querySelectorAll('button'))button.disabled=true;
    try {await submission();dialog.close();await show();}
    catch(error){if(dialog.open){$('#libraryDialogError').textContent=error.message;$('#libraryDialogError').hidden=false;}else onError(error);}
    finally {saving=false;for(const button of dialog.querySelectorAll('button'))button.disabled=false;}
  };
  const noteDialog=$('#reportNoteDialog');
  let noteRequest=0, noteTrigger, noteReport;
  function closeNote() {if(noteDialog.open)noteDialog.close();}
  noteDialog.onclose=()=>{
    noteRequest++;
    if(active && noteTrigger?.isConnected)noteTrigger.focus({preventScroll:true});
    noteTrigger=null;noteReport=null;
  };
  $('#reportNoteClose').onclick=closeNote;
  // Close only when both ends of a click are on the backdrop, not after selecting text.
  let backdropStart=false;
  const outside=event=>{const r=noteDialog.getBoundingClientRect();return event.target===noteDialog &&
    (event.clientX<r.left || event.clientX>r.right || event.clientY<r.top || event.clientY>r.bottom);};
  noteDialog.onpointerdown=event=>{backdropStart=outside(event);};
  noteDialog.onclick=event=>{if(backdropStart && outside(event))closeNote();backdropStart=false;};
  async function loadNote() {
    const request=++noteRequest, report=noteReport;
    const status=$('#reportNoteStatus'), summary=$('#reportNoteSummary'), explanation=$('#reportNoteExplanation');
    const summarySection=$('#reportNoteSummarySection'), explanationSection=$('#reportNoteExplanationSection');
    status.textContent='Loading report note…';status.hidden=false;
    summary.textContent='';summarySection.hidden=true;explanation.textContent='';explanationSection.hidden=true;
    $('#reportNoteRetry').hidden=true;
    $('#reportNoteBody').scrollTop=0;$('#reportNoteBody').setAttribute('aria-busy','true');
    try {
      const value=await note(report.report_id);
      if(request!==noteRequest || !noteDialog.open)return;
      $('#reportNoteTitle').textContent=value.title;
      summary.textContent=value.summary??'';summarySection.hidden=!summary.textContent.trim();
      explanation.textContent=value.explanation??'';explanationSection.hidden=!explanation.textContent.trim();
      status.textContent='No report note has been added.';status.hidden=!(summarySection.hidden && explanationSection.hidden);
    } catch(error) {
      if(request!==noteRequest || !noteDialog.open)return;
      status.textContent='Could not load the report note. Please try again.';
      $('#reportNoteRetry').hidden=false;
    } finally {
      if(request===noteRequest)$('#reportNoteBody').removeAttribute('aria-busy');
    }
  }
  $('#reportNoteRetry').onclick=()=>loadNote();
  function showNote(report,trigger) {
    for(const menu of root.querySelectorAll('details[open]'))menu.open=false;
    noteReport=report;noteTrigger=trigger;
    $('#reportNoteTitle').textContent=report.title;
    noteDialog.showModal();$('#reportNoteClose').focus();
    return loadNote();
  }
  function actionMenu(report) {
    const details=el('details','library-menu'), summary=el('summary','','···'), menu=el('div','');
    summary.setAttribute('aria-label',`Options for ${report.title}`);details.append(summary,menu);
    exclusiveMenu(details);
    const action=(label,handler,danger=false)=>{const b=el('button','group-menu-choice',label);b.type='button';if(danger)b.dataset.danger='';b.onclick=handler;menu.append(b);return b;};
    const organizationAction=(...args)=>{const button=action(...args);button.dataset.organization='true';return button;};
    if(note)action('Report note',()=>showNote(report,summary));
    if(report.deleted_at) {
      organizationAction('Restore report',()=>edit({title:'Restore report?',message:report.title,confirm:'Restore',submit:()=>organize({action:'restore_reports',report_ids:[report.report_id]})}));
    } else {
      if (addToChat) {
        const add = action('Add to chat', async () => {
          if (add.disabled) return;
          add.disabled = true;
          try {
            await addToChat(report);
            details.open = false;summary.focus();
          } catch (error) {onError(error);}
          finally {add.disabled = !canAddToChat();}
        });
        add.disabled = !canAddToChat();
        if (add.disabled) add.title = 'This host does not support adding reports to a chat draft.';
      }
      action('Rename',()=>edit({title:'Rename report',name:report.title,submit:()=>organize({action:'rename_report',report_id:report.report_id,expected_revision:report.revision,name:$('#libraryName').value.trim()})}));
      organizationAction('Move to folder',()=>edit({title:'Move report',message:report.title,move:report.folder_id??'',confirm:'Move',submit:()=>organize({action:'move_reports',report_ids:[report.report_id],folder_id:$('#libraryMove').value||null})}));
      organizationAction('Move to Trash',()=>edit({title:'Move to Trash?',message:`“${report.title}” will leave your library. You can restore it from Trash; the report and original data are kept.`,confirm:'Move to Trash',submit:()=>organize({action:'trash_reports',report_ids:[report.report_id]})}),true);
    }
    return details;
  }
  // Decorative previews are fetched only for visible rows, two at a time.
  // A failed preview never prevents opening or organising a report.
  const previews = new WeakMap(), previewSVG = new WeakMap(), queue = [], previewCache = new Map();
  const stopTheme = subscribeTheme(() => {
    for (const img of root.querySelectorAll('.library-thumbnail')) {
      const svg = previewSVG.get(img);
      if (svg) img.src = thumbnailImage(svg, document);
    }
  });
  let loadingPreviews = 0;
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) if (entry.isIntersecting) {
      observer.unobserve(entry.target);
      queue.push(entry.target);
    }
    loadPreviews();
  }, {root, rootMargin:'0px'});
  function loadPreviews() {
    while (loadingPreviews < 2 && queue.length) {
      const img = queue.shift();
      if (!img.isConnected) continue;
      loadingPreviews++;
      const report = previews.get(img);
      Promise.resolve().then(() => {
        const key = report.report_id + ':' + report.revision;
        if (!previewCache.has(key)) {
          const pending = thumbnail(report.report_id);
          previewCache.set(key, pending);
          pending.catch(() => previewCache.delete(key));
          if (previewCache.size > 100) previewCache.delete(previewCache.keys().next().value);
        }
        return previewCache.get(key);
      }).then(value => {
        if (!img.isConnected) return;
        if (!value) return;
        previewSVG.set(img, value.svg);
        img.src = thumbnailImage(value.svg, document);
        img.title = 'Preview: ' + value.title;
        img.style.visibility = 'visible';
      }).catch(() => {}).finally(() => {loadingPreviews--;loadPreviews();});
    }
  }
  // Keep intrinsic label widths measurable, even when hidden. Only the row's
  // available width triggers layout; scrolling and previews do not refit labels.
  const titleRows = new WeakMap();
  const titleObserver = new ResizeObserver(entries => {
    const layouts = entries.map(({target,contentRect}) => {
      const state = titleRows.get(target);
      if (!state || contentRect.width <= 0) return null;
      const widths = state.labels.map(label => label.scrollWidth);
      state.badgeWidth ??= state.more.scrollWidth;
      const gap = 6, width = contentRect.width;
      let visible = widths.length, firstWidth = null;
      if (widths.reduce((sum,w) => sum+w,0) + gap*(widths.length-1) > width) {
        const available = Math.max(0,width-state.badgeWidth-gap);
        let used = 0;visible = 0;
        for (const w of widths) {
          const next = used + (visible ? gap : 0) + w;
          if (next > available) break;
          used = next;visible++;
        }
        if (!visible && available > 0) {visible=1;firstWidth=available;}
      }
      return {state,visible,firstWidth};
    });
    for (const layout of layouts) if (layout) {
      const {state,visible,firstWidth} = layout;
      state.labels.forEach((label,i) => {
        label.style.visibility = i < visible ? 'visible' : 'hidden';
        if (!i) label.style.maxWidth = firstWidth === null ? '' : firstWidth+'px';
      });
      const remaining = state.labels.length-visible;
      state.more.textContent = '+'+remaining;
      state.more.style.visibility = remaining ? 'visible' : 'hidden';
      state.more.title = state.labels.slice(visible).map(label => label.textContent).join(' · ');
      state.more.setAttribute('aria-label',remaining+' more items: '+state.more.title);
    }
  });
  function contentTitles(titles) {
    const row = el('span','library-spectra'), track = el('span','library-spectra-track');
    const labels = titles.map(title => el('span','library-spectrum-title',title));
    const more = el('span','library-spectra-more','+'+titles.length);
    row.title = titles.join(' · ');
    track.append(...labels);row.append(track,more);
    titleRows.set(row,{labels,more});titleObserver.observe(row);
    return row;
  }
  async function openReport(id, row, button) {
    // One deliberate opening at a time; further clicks must not queue reports.
    if (opening) return;
    opening = true;
    button.disabled = true;
    row.setAttribute('aria-busy', 'true');
    try {
      await open(id);
    } catch (error) {
      onError(error);
    } finally {
      opening = false;
      button.disabled = false;
      row.removeAttribute('aria-busy');
    }
  }
  function row(report) {
    const row=el('div','library-row'), button=el('button','library-open'), text=el('span','library-row-text');button.type='button';
    row.dataset.reportId=report.report_id;
    text.append(el('span','library-row-title',report.title));button.title=report.title;
    const c=report.counts;
    const counts=el('span','library-row-counts');
    for (const [value,label] of [[c.sources,c.sources===1?'source':'sources'],[c.observations,c.observations===1?'observation':'observations'],[c.molecules,c.molecules===1?'molecule':'molecules']]) {
      const count = el('span','',number(value)+' '+label);
      if (label === 'source' || label === 'sources') count.title = 'Saved provenance records, not unique files or experiments.';
      counts.append(count);
    }
    text.append(counts);
    if (report.contents.length) text.append(contentTitles(report.contents));
    const date=report.updated_at?new Date(report.updated_at):null,time=el('time','library-row-date',date?new Intl.DateTimeFormat(undefined,{day:'numeric',month:'short',...(date.getFullYear()!==new Date().getFullYear()?{year:'numeric'}:{})}).format(date):'Date unknown');
    if(report.updated_at)time.dateTime=report.updated_at;
    time.title=[report.created_at?'Created '+new Date(report.created_at).toLocaleString():'Created: unknown',date?'Updated '+date.toLocaleString():'Updated: unknown'].join('\n');
    if(thumbnail) {
      const img=el('img','library-thumbnail');img.alt='';img.setAttribute('aria-hidden','true');img.style.visibility='hidden';
      previews.set(img,report);button.append(img);observer.observe(img);
    }
    button.append(text,time);row.append(button,actionMenu(report));
    button.onclick=()=>openReport(report.report_id,row,button);
    return row;
  }
  function render(result,append=false) {
    // Returning from a spectrum still fetches fresh metadata, but unchanged rows
    // keep their decoded previews and measured labels instead of flashing again.
    const signature=JSON.stringify(result.reports);
    if(append || signature!==JSON.stringify(renderedReports)) {
      if(!append){titleObserver.disconnect();observer.disconnect();queue.length=0;container.replaceChildren();offset=0;}
      for(const report of result.reports)container.append(row(report));offset+=result.reports.length;
      renderedReports=append?[...renderedReports,...result.reports]:result.reports;
    }
    const stats=$('#libraryStatistics');
    for(const [key,label] of [['reports','reports'],['sources','sources'],['observations','observations'],['molecules','molecules']])stats.querySelector(`[data-stat-count="${key}"]`).textContent=`${number(result.statistics[key])} ${label}`;
    refreshFailures=0;
    delete root.dataset.libraryBlocked;
    const upgrade=libraryUpgradeMessage(result);
    if(showUpgrade)showUpgrade(upgrade);else renderLibraryUpgrade($('#libraryUpgrade'),upgrade);
    const sharedUpgrade=Boolean(result.library_notice);
    for(const button of container.querySelectorAll('button'))if(button.dataset.organization==='true') {
      button.disabled=sharedUpgrade;button.title=sharedUpgrade?'Convert the library before moving reports.':'';
    }
    for(const id of ['newFolder','renameFolder','deleteFolder'])$("#"+id).disabled=sharedUpgrade;
    const upgradeCount=(result.unavailable_reports??[]).filter(needsReportUpgrade).length;
    const unavailable=result.unavailable_reports?.length ?? 0;
    const issues=$('#unavailableReports'), issueSignature=JSON.stringify(result.unavailable_reports??[]);
    if(issues && unavailableSignature!==issueSignature) {
      unavailableSignature=issueSignature;issues.hidden=!unavailable;
      issues.querySelector('summary').textContent=upgradeCount===unavailable ? 'Reports from an older version' : number(unavailable)+(unavailable===1?' report needs attention':' reports need attention');
      const items=issues.querySelector('div');items.replaceChildren();
      for(const problem of result.unavailable_reports??[]) {
        const item=el('div','library-unavailable-item'), title=el('strong','',problem.title||'Saved report'), notice=el('div','');
        item.append(title,notice);
        if(needsReportUpgrade(problem))notice.textContent='Saved with an older version of SpecDeck. Convert it to the current format to open it.';
        else showErrorNotice(notice, {code:problem.code,diagnostic:problem.diagnostic||problem.reason}, {
          message:problem.reason, retry:async()=>{if(opening)return;opening=true;try{await open(problem.report_id);}finally{opening=false;}}
        });
        items.append(item);
      }
    }
    stats.title='Totals across available saved reports, excluding Trash. Sources are provenance records, not unique files or experiments. Observations include those with integral measurements. Molecules are records, not unique structures.';
    const diamond=$('#libraryDiamond'),milestones=libraryMilestones(result.statistics);
    diamond.dataset.green=String(milestones.green);diamond.dataset.gold=String(milestones.gold);diamond.dataset.sparkles=String(milestones.sparkles);
    diamond.title=`${number(result.statistics.reports)} saved reports · ${number(result.statistics.observations)} saved observations`;diamond.setAttribute('aria-label',diamond.title);
    folders=result.folders;
    const selected=folder.dataset.value;
    filterOptions(folder,[['all','All reports'],['unfiled','Unfiled'],...folders.map(f=>[f.id,`${f.name} (${f.count})`]),['trash',`Trash (${result.trash_count})`]],selected);
    $('#folderActions').hidden=!folders.some(f=>f.id===folder.dataset.value);
    more.hidden=offset>=result.total;
    $('#emptyLibrary').hidden=result.statistics.reports>0 || unavailable>0 || folder.dataset.value==='trash';
    $('#nativeStatus').textContent=upgradeCount===unavailable && upgradeCount>0 ? '' : unavailable ? `${number(unavailable)} ${unavailable===1?'report':'reports'} unavailable. Counts exclude ${unavailable===1?'it':'them'}.`
      :result.total?(search.value.trim()?`${number(result.total)} ${result.total===1?'report':'reports'} found`:'')
      :search.value.trim()?'No matching reports.':folder.dataset.value==='trash'?'Trash is empty.':folder.dataset.value==='all'?'Your library is ready.':'No reports in this folder.';
  }
  async function show(initial) {
    const returning=returnScroll!==null;
    if(returning) {root.scrollTop=returnScroll;returnScroll=null;}
    active=true;clearTimeout(refreshTimer);
    clearTimeout(timer);timer=undefined;const request=++generation;more.hidden=true;root.setAttribute('aria-busy','true');
    try {
      const result=returning ? await loadedReports(query())
        : initial&&!search.value.trim()&&folder.dataset.value==='all'&&sort.dataset.value==='updated'?initial:await list({...query(),limit:50});
      if(request===generation) {if(returning) renderInPlace(result);else render(result);}
    }
    finally{if(request===generation)root.removeAttribute('aria-busy');scheduleRefresh();}
  }
  function canRefresh() {
    return active && !root.hidden && !document.hidden && !saving && !opening && !dialog.open && !noteDialog.open &&
      !root.querySelector('details[open]') && !more.disabled && !root.hasAttribute('aria-busy') &&
      !timer && document.activeElement?.tagName !== 'SELECT';
  }
  function scheduleRefresh() {
    clearTimeout(refreshTimer);
    if(active && !document.hidden) refreshTimer=setTimeout(refresh,Math.min(30000,5000*2**refreshFailures));
  }
  async function loadedReports(parameters) {
    const count=Math.max(50,offset), reports=[];
    let result;
    do {
      result=await list({...parameters,offset:reports.length,limit:Math.min(100,count-reports.length)});
      reports.push(...result.reports);
    } while(result.reports.length && reports.length<count && reports.length<result.total);
    return {...result,reports};
  }
  function renderInPlace(result) {
    const scroll=root.scrollTop, top=root.getBoundingClientRect().top;
    const ids=new Set(result.reports.map(report=>report.report_id));
    const anchor=scroll>0 ? [...container.children].find(row=>ids.has(row.dataset.reportId) && row.getBoundingClientRect().bottom>top) : undefined;
    const position=anchor?.getBoundingClientRect().top;
    const focused=document.activeElement, focusedRow=focused?.closest('.library-row');
    render(result);
    const replacement=anchor && [...container.children].find(row=>row.dataset.reportId===anchor.dataset.reportId);
    root.scrollTop=scroll;
    if(replacement) root.scrollTop+=replacement.getBoundingClientRect().top-position;
    if(focusedRow && !focused.isConnected) {
      const row=[...container.children].find(row=>row.dataset.reportId===focusedRow.dataset.reportId);
      (row?.querySelector(focused.tagName==='SUMMARY'?'summary':'.library-open') || $('#toggleLibrarySearch')).focus({preventScroll:true});
    }
  }
  async function refresh() {
    if(refreshing) return;
    if(!canRefresh()) {scheduleRefresh();return;}
    refreshing=true;
    const request=generation, parameters=query();
    try {
      let result, removedFolder=false;
      try {result=await loadedReports(parameters);}
      catch(error) {
        if(['all','unfiled','trash'].includes(parameters.folder)) throw error;
        result=await loadedReports({...parameters,folder:'all'});
        if(result.folders.some(folder=>folder.id===parameters.folder)) throw error;
        removedFolder=true;
      }
      if(request===generation && canRefresh()) {
        if(removedFolder) folder.dataset.value='all';
        renderInPlace(result);
      }
    } catch(error) {
      refreshFailures=Math.min(refreshFailures+1,3);
      // Retain the last successful listing; identify a refresh failure without stealing focus.
      if(request===generation && active) $('#nativeStatus').textContent='Could not refresh reports. Showing the last loaded list; use Refresh to retry.';
    }
    finally {refreshing=false;scheduleRefresh();}
  }
  function resume() {clearTimeout(refreshTimer);void refresh();}
  document.addEventListener('visibilitychange',resume);
  document.defaultView?.addEventListener('focus',resume);
  function hide() {noteRequest++;noteTrigger=null;closeNote();if(active) returnScroll=root.scrollTop;active=false;generation++;clearTimeout(refreshTimer);}
  function dispose() {
    hide();clearTimeout(timer);observer.disconnect();titleObserver.disconnect();stopTheme();
    document.removeEventListener('visibilitychange',resume);
    document.defaultView?.removeEventListener('focus',resume);
  }
  const searchPanel=$('#librarySearch'), searchToggle=$('#toggleLibrarySearch');
  function toggleSearch() {
    const expanded=searchPanel.hidden;
    searchPanel.hidden=!expanded;searchToggle.setAttribute('aria-expanded',String(expanded));
    if(expanded) search.focus();
    else {
      searchToggle.focus();
      if(search.value){search.value='';void show().catch(onError);}
    }
  }
  searchToggle.onclick=toggleSearch;
  search.onkeydown=event=>{if(event.key==='Escape'){event.preventDefault();toggleSearch();}};
  search.oninput=()=>{generation++;clearTimeout(timer);more.hidden=true;timer=setTimeout(()=>void show().catch(onError),180);};
  more.onclick=async()=>{const request=++generation;more.disabled=true;try{const result=await list({...query(),offset,limit:50});if(request===generation)render(result,true);}catch(e){onError(e);}finally{more.disabled=false;}};
  $('#newFolder').onclick=()=>edit({title:'New folder',name:'',confirm:'Create',submit:async()=>{const result=await organize({action:'create_folder',name:$('#libraryName').value.trim()});filterOptions(folder,[[result.folder_id,$('#libraryName').value]],result.folder_id);}});
  $('#renameFolder').onclick=()=>edit({title:'Rename folder',name:folders.find(f=>f.id===folder.dataset.value)?.name??'',submit:()=>organize({action:'rename_folder',folder_id:folder.dataset.value,name:$('#libraryName').value.trim()})});
  $('#deleteFolder').onclick=()=>edit({title:'Remove folder?',message:'The reports will be kept in Unfiled.',confirm:'Remove folder',submit:async()=>{await organize({action:'delete_folder',folder_id:folder.dataset.value});folder.dataset.value='unfiled';}});
  root.addEventListener('keydown',event=>{
    if (event.key !== 'Escape') return;
    for (const menu of root.querySelectorAll('details[open]')) {
      menu.open=false;menu.querySelector('summary').focus();event.preventDefault();
    }
  });
  root.addEventListener('click',event=>{for(const menu of root.querySelectorAll('details[open]'))if(!event.composedPath().includes(menu))menu.open=false;});
  return {show,hide,dispose};
}
