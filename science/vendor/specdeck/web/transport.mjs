// Rendering depends on this small interface, never on a particular host.
import { createViewerSession } from './viewer-session.mjs';
let active = {
  async request(route, options = {}) {
    const response = await fetch('api/' + route, {...options, headers: {'Content-Type':'application/json', ...options.headers}});
    const value = await response.json();
    if (!response.ok) throw new Error(value.error || response.statusText);
    return value;
  },
  async table(dataset_id,revision,offset=0) {return this.request('tables/'+encodeURIComponent(dataset_id)+'?revision='+revision+'&offset='+offset);},
  fetch: (...args) => fetch(...args),
  session: options => createViewerSession(options),
};
export function configureTransport(value) { active = value; }
export function getTransport() { return active; }
