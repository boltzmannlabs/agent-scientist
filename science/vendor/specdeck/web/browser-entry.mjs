import {parseDestination} from './view-links.mjs';
import {configureTransport} from './transport.mjs';
import {createBrowserTransport} from './browser-transport.mjs';
import {showErrorNotice} from './error-notice.mjs';

try {
  const query = new URLSearchParams(location.search);
  if (query.getAll('path').length !== 1) throw new Error('Open this report using a SpecDeck view link.');
  const destination = parseDestination(query.get('path'));
  if (!destination) throw new Error('A report view is required.');
  configureTransport(createBrowserTransport(destination.report_id));
  const viewer = await import('./app.mjs');
  await viewer.initialLoad;
  await viewer.focusDestination(destination);
} catch (error) {
  showErrorNotice(document.getElementById('errorBanner'), error, {message:'Could not open this view.', retry:() => location.reload()});
}
