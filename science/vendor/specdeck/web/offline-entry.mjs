import {configureTransport} from './transport.mjs';
import {createOfflineTransport} from './offline-transport.mjs';
import {initializeExportHeader} from './offline-header.mjs';
initializeExportHeader();
try {
  const payload=JSON.parse(document.getElementById('specdeck-snapshot').textContent);
  const transport=await createOfflineTransport(payload);
  configureTransport(transport);
  const viewer=await import('./app.mjs');
  await viewer.initialLoad;
  if(payload.view_id)await viewer.focusDestination({report_id:transport.state.report_id??transport.state.revision.slice(0,24),view_id:payload.view_id});
} catch(error) {
  const notice=document.getElementById('errorBanner');
  notice.hidden=false;notice.textContent='Could not open this report: '+error.message;
}
