import {decodeError, readError} from './error-notice.mjs';
import {createViewerSession} from './viewer-session.mjs';

export function createBrowserTransport(reportId, fetcher = fetch) {
  let cached;
  async function request(route, values = {}, signal) {
    const query = new URLSearchParams({report_id:reportId, ...values});
    const response = await fetcher('api/' + route + '?' + query, {signal});
    if (!response.ok) throw decodeError(new Error(JSON.stringify(await response.json())));
    return response;
  }
  return {
    async request(route) {
      if (route !== 'session') throw new Error('Unknown viewer request');
      const value = await (await request('state', cached ? {known:cached.version} : {})).json();
      if (!value.unchanged) cached = value;
      return cached;
    },
    asset:async (asset_id, revision) => (await request('asset', {asset_id, revision})).json(),
    async table(dataset_id, revision, offset = 0) {
      try {return await (await request('table', {dataset_id, revision, offset})).json();}
      catch(error){throw readError(error);}
    },
    async fetch(route, {signal} = {}) {
      const match = /^api\/arrays\/([^/]+)\/(x|y|z)\?revision=(.+)$/.exec(route);
      if (!match) throw new Error('Unknown array request');
      const [, encodedId, axis, encodedRevision] = match;
      const dataset_id = decodeURIComponent(encodedId), revision = decodeURIComponent(encodedRevision);
      const length = cached?.datasets.find(d => d.id === dataset_id)?.lengths[axis];
      if (!Number.isSafeInteger(length) || length < 0) throw new Error('Missing array metadata');
      const bytes = new Uint8Array(length * 8);
      let cursor = 0;
      async function worker() {
        while (cursor < length) {
          const offset = cursor, count = Math.min(65536, length - offset); cursor += count;
          signal?.throwIfAborted();
          const response = await request('array', {dataset_id, axis, revision, offset, count}, signal);
          const part = new Uint8Array(await response.arrayBuffer());
          if (part.length !== count * 8) throw new Error('Incomplete array chunk');
          bytes.set(part, offset * 8);
        }
      }
      await Promise.all(Array.from({length:Math.min(4, Math.ceil(length / 65536))}, worker));
      return {ok:true, arrayBuffer:async () => bytes.buffer};
    },
    session:options => createViewerSession(options),
  };
}
