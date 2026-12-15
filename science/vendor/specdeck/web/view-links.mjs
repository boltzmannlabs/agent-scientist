import { validRange, validateViewRange } from './view-ranges.mjs';
import { viewDisplaysAnchor } from './view-group-model.mjs';

// A destination is presentation state; it never changes report records.
const recordId = /^(?!\.{1,2}$)[\w.-]+$/;
const reportId = /^[a-f0-9]{24}$/;
function check(ok, message) { if (!ok) throw new Error(message); }
export function validateDestination(value, report) {
  check(reportId.test(value.report_id), 'Invalid report_id');
  check(typeof value.view_id === 'string' && recordId.test(value.view_id), 'Invalid view_id');
  if (value.annotation_id !== undefined) check(typeof value.annotation_id === 'string' && recordId.test(value.annotation_id), 'Invalid annotation_id');
  const bounds = value.bounds;
  if (bounds !== undefined) {
    check(bounds && typeof bounds === 'object' && !Array.isArray(bounds) && Object.keys(bounds).length > 0 && Object.keys(bounds).every(a => ['x','y'].includes(a)), 'Bounds must contain x or y ranges');
    for (const range of Object.values(bounds)) check(validRange(range), 'Bounds must be finite increasing pairs');
  }
  if (!report) return;
  const view = report.views.find(v => v.id === value.view_id);
  check(view, 'Linked view no longer exists');
  const annotation = value.annotation_id === undefined ? undefined : report.annotations.find(a => a.id === value.annotation_id);
  if (value.annotation_id !== undefined) {
    check(annotation, 'Linked observation no longer exists');
    check(viewDisplaysAnchor(view, annotation.anchor), 'Observation is not displayed in the linked view');
  }
  for (const [axis, range] of Object.entries(bounds || {})) {
    check(view.series?.length, 'Axis bounds require a spectral view');
    validateViewRange(range, axis, view, report.datasets);
  }
  return {view, annotation};
}
export function destinationPath(value) {
  validateDestination(value);
  const query = new URLSearchParams({view:value.view_id});
  if (value.annotation_id !== undefined) query.set('annotation', value.annotation_id);
  for (const [axis, range] of Object.entries(value.bounds || {})) {
    query.set(axis+'min', String(range[0])); query.set(axis+'max', String(range[1]));
  }
  return '/reports/' + value.report_id + '?' + query;
}
export function parseDestination(path) {
  check(typeof path === 'string' && path.length <= 4096 && path.startsWith('/') && !path.startsWith('//') && !/[#\\]/.test(path), 'Invalid SpecDeck destination');
  if (path === '/') return null;
  const url = new URL(path, 'https://specdeck.invalid');
  const match = /^\/reports\/([a-f0-9]{24})$/.exec(url.pathname);
  check(match, 'Unknown SpecDeck destination');
  const allowed = ['view','annotation','xmin','xmax','ymin','ymax'];
  for (const key of url.searchParams.keys()) check(allowed.includes(key) && url.searchParams.getAll(key).length === 1, 'Unknown or repeated link parameter');
  const value = {report_id:match[1], view_id:url.searchParams.get('view')};
  if (url.searchParams.has('annotation')) value.annotation_id = url.searchParams.get('annotation');
  for (const axis of ['x','y']) {
    const lo = url.searchParams.get(axis+'min'), hi = url.searchParams.get(axis+'max');
    if (lo !== null || hi !== null) {
      check(lo?.trim() && hi?.trim(), 'Link bounds require both endpoints');
      (value.bounds ??= {})[axis] = [Number(lo), Number(hi)];
    }
  }
  validateDestination(value);
  return value;
}
