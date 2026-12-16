import {deepLink} from '../hosts/codex/viewer.mjs';
import {libraryProblem,createMigrationPanel} from './library-upgrade.mjs';
import {RELEASE_VERSION} from '../src/release-version.mjs';
import {showErrorNotice, decodeError} from './error-notice.mjs';
import {initializeTheme, updateHostTheme} from './theme.mjs';
import { parseDestination } from './view-links.mjs';
import { createHostPresentation } from './host-presentation.mjs';
import { createReportLibrary } from './report-library.mjs';
import iconURL from '../assets/specdeck-icon.png';
import { App, applyHostStyleVariables } from '@modelcontextprotocol/ext-apps';
import { configureTransport } from './transport.mjs';
import { createNativeTransport } from './native-transport.mjs';
const $ = id => document.getElementById(id);
const app = new App({name:'SpecDeck',version:RELEASE_VERSION}, {availableDisplayModes:['inline','fullscreen']});
let viewer, initial, connected = false, ready = false, selecting = Promise.resolve();
let pendingLink, retryAction;
function fail(error) {
  const problem=libraryProblem(decodeError(error));
  if(problem) {
    reportLibrary.hide();
    $('nativeHome').hidden=false;$('nativeHome').dataset.libraryBlocked='true';
    document.querySelector('.app-shell').hidden=true;
    $('nativeError').hidden=true;$('nativeStatus').textContent='';
    migrationPanel.show(problem);
    return;
  }
  const notice = $('nativeError');
  if(document.querySelector('.app-shell').hidden) {
    $('nativeHome').hidden=false;
    $('nativeStatus').textContent='Could not finish loading. Your saved reports have not been changed.';
  }
  showErrorNotice(notice,decodeError(error),{message:ready?'Could not open the report or library.':'SpecDeck could not connect.',
    retry:retryAction,back:ready?()=>showReports():undefined});
}
const transport=createNativeTransport(app, {
  icon: {src: iconURL, mimeType: 'image/png', sizes: ['128x128']},
  status:message => {
    $('nativeError').textContent = message;
    $('nativeError').hidden = !message;
  },
  selectionChanged:values => viewer?.setChatSelection(values),
});
configureTransport(transport);
initializeTheme();
const presentation = createHostPresentation(app, document, fail);
function hostContext(context) {
  presentation.update(context);
  if(context?.styles?.variables) applyHostStyleVariables(context.styles.variables);
  updateHostTheme(context);
  transport.hostContext(context);
  if (deepLink(context) !== undefined) {
    pendingLink = {path: deepLink(context)};
    if (ready) void navigateLink(pendingLink);
  }
}
app.onhostcontextchanged=hostContext;
app.ontoolresult=result => {
  if(result.isError) {fail(decodeError(new Error(result.content?.[0]?.text || 'Could not open SpecDeck'))); return;}
  initial=result.structuredContent?.result;
  const value = initial;
  if(ready && !pendingLink) void navigate(() => display(value)).catch(fail);
};
app.onteardown=async () => {migrationPanel.dispose();reportLibrary.dispose();await transport.dispose();return {};};
function navigate(action) {
  selecting = selecting.catch(() => {}).then(action);
  return selecting;
}
const migrationPanel=createMigrationPanel($('libraryUpgrade'),{
  status:()=>transport.migrationStatus(),migrate:action=>transport.migrate(action),refresh:()=>showReports().catch(fail),
});
const reportLibrary = createReportLibrary($('nativeHome'), {
  showUpgrade: value => migrationPanel.show(value),
  list: args => transport.list(args),
  organize: args => transport.organize(args),
  thumbnail: id => transport.thumbnail(id),
  note: id => transport.note(id),
  addToChat: report => transport.addReportToChat(report),
  canAddToChat: () => transport.canAddReportToChat(),
  open: id => navigate(() => activate(id)),
  onError: fail,
});
async function showReports(result) {
  retryAction=()=>showReports();
  if (viewer) await transport.pause();
  $('nativeError').hidden=true;
  $('nativeHome').hidden=false;
  document.querySelector('.app-shell').hidden=true;
  await reportLibrary.show(result?.reports ? result : undefined);
}
async function activate(id, destination, current = () => true) {
  retryAction=()=>navigate(()=>activate(id,destination));
  $('nativeError').hidden=true;
  const shell = document.querySelector('.app-shell');
  shell.hidden=true;
  await transport.activate(id);
  try {
    // Keep the library visible until the new report's initial view is ready.
    if (viewer) {
      await viewer.reloadReport();
    } else {
      viewer = await import('./app.mjs');
      await viewer.initialLoad;
    }
    if (destination) await viewer.focusDestination(destination, current);
    if (current()) {migrationPanel.hide();showViewer();}
  } catch(error) {await transport.pause();throw error;}
}
function showViewer() {
  reportLibrary.hide();
  $('nativeError').hidden=true;
  $('reportLibraryButton').hidden=false;
  $('nativeHome').hidden=true;
  document.querySelector('.app-shell').hidden=false;
  $('regionModeButton').disabled = !app.getHostCapabilities()?.updateModelContext;
  if ($('regionModeButton').disabled)
    fail(new Error('This host does not support adding selections to chat.'));
}
// Capture each request once; only the latest may focus the viewer or report an error.
function navigateLink(request) {
  return navigate(() => followLink(request)).catch(error => {
    if (request === pendingLink) fail(error);
  });
}
async function followLink(request) {
  const current = () => request === pendingLink;
  if (!current()) return;
  const destination = parseDestination(request.path);
  if (!destination) { await showReports(); return; }
  if (!viewer || transport.reportId !== destination.report_id || transport.closed) {
    await activate(destination.report_id, destination, current);
  } else {
    await viewer.focusDestination(destination, current);
    if (current()) showViewer();
  }
}
async function display(value) {
  retryAction=()=>navigate(()=>display(value));
  if(value?.file) {
    $('nativeStatus').textContent='Loading experimental file…';
    const response=await app.callServerTool({name:'viewer_open_file',arguments:{file:value.file}});
    if(response.isError) {
      let problem;
      try { problem=JSON.parse(response.content?.find(c=>c.type==='text')?.text); } catch {}
      throw Object.assign(new Error([problem?.error ?? 'Could not open experimental file.',problem?.recovery].filter(Boolean).join(' ')),{code:problem?.code});
    }
    const loaded=response.structuredContent?.result;
    if(!loaded?.report_id) throw new Error('The file loader returned no report.');
    await activate(loaded.report_id);
    if(loaded.warnings?.length) fail(new Error(loaded.warnings.join(' ')));
  }
  else if(value?.report_id) await activate(value.report_id);
  else await showReports(value);
}
async function openLibrary() {
  const buttons=[$('reportLibraryButton'), $('refreshLibrary')];
  for (const button of buttons) button.disabled=true;
  try {
    await navigate(async () => {
      await showReports();
      for (const button of buttons) button.disabled=false;
      ($('librarySearch').hidden?$('toggleLibrarySearch'):$('reportSearch')).focus({preventScroll:true});
    });
  } catch(error) {fail(error);}
  finally {for (const button of buttons) button.disabled=false;}
}
$('reportLibraryButton').onclick=openLibrary;
$('refreshLibrary').onclick=openLibrary;
async function connectViewer() {
  if(!connected) {await app.connect();connected=true;}
  hostContext(app.getHostContext());
  if(!app.getHostCapabilities()?.serverResources || !app.getHostCapabilities()?.serverTools)
    throw new Error('This host does not provide the MCP resources and tools required by the SpecDeck viewer. The report is still accessible through agent tools.');
  ready=true;
  if(pendingLink) await navigateLink(pendingLink);
  else if(initial) await navigate(() => display(initial));
  else $('nativeStatus').textContent='Waiting for the report…';
}
retryAction=connectViewer;
try {await connectViewer();} catch(e) {fail(e);}
