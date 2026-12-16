import {contextMetadata, contextUpdateId, hasAttachedContext, attachedContext, canAddReportToChat, reportDraftMessage} from '../hosts/codex/viewer.mjs';
import {decodeError, readError} from './error-notice.mjs';
import {selectionPayload, backgroundContext} from './selection-evidence.mjs';
// Only this adapter knows about MCP Apps. No localhost, cross-origin fetches,
// global OpenAI object or host-name branching is used by the viewer.
export function createNativeTransport(app, {status, selectionChanged, icon} = {}) {
  let reportId, cached, contextJSON, contextWrite = Promise.resolve(), closed = false;
  let generation = 0, disposed = false;
  let contextItems = [], writesPending = 0, writeVersion = 0, sendingVersion = 0;
  let deferredHostContext, viewingBlock = null;
  const ownContextUpdates = new Set();
  async function tool(name, args) {
    const result = await app.callServerTool({name, arguments: args});
    if(result.isError) throw decodeError(new Error(result.content?.find(c => c.type === 'text')?.text || 'SpecDeck operation failed'));
    return result.structuredContent.result;
  }
  async function resource(uri, signal) {
    const result = await app.readServerResource({uri}, {signal});
    if(result.isError || result.error) {
      const detail=result.error?.message || result.error || result.content?.find(c=>c.type==='text')?.text;
      throw decodeError(new Error(typeof detail==='string'?detail:JSON.stringify(detail ?? result)));
    }
    if (result.contents?.length !== 1) throw Object.assign(new Error('Incomplete SpecDeck resource'),{code:'incomplete_resource'});
    return result.contents[0];
  }
  async function state() {
    const id = reportId, selectedGeneration = generation;
    const value = JSON.parse((await resource(`specdeck://reports/${id}/state${cached?.version ? '/'+cached.version : ''}`)).text);
    if(selectedGeneration !== generation || closed) throw new Error('Report selection changed');
    if(!value.unchanged) cached = value;
    return cached;
  }
  // Selection snapshots and the current view share one replaceable host context.
  function context(value) {
    if (closed || !app.getHostCapabilities()?.updateModelContext) return;
    const values = value ? (Array.isArray(value) ? value : [value]) : [];
    const items = values.map(value => ({
      value,
      block: {
        type: 'text',
        text: (value.selection_label || value.view_title || 'SpecDeck selection') + '\n' + JSON.stringify({report_id: reportId, ...selectionPayload(value)}),
        _meta: contextMetadata(value.selected_annotation_title || ({point: 'Selected point', region: 'Selected region', regions: 'Selected regions'}[value.selected_anchor?.kind]) ||
            value.selection_label || value.view_title || 'SpecDeck selection', icon),
      },
    }));
    const content = [...(viewingBlock ? [viewingBlock] : []), ...items.map(item => item.block)];
    const json = JSON.stringify(content);
    if (json === contextJSON) return contextWrite;
    contextJSON = json;
    contextItems = items;
    writesPending++;
    const version = ++writeVersion;
    contextWrite = contextWrite.catch(() => {}).then(async () => {
      // Skip snapshots superseded while a previous host write was pending.
      if (version !== writeVersion) return;
      sendingVersion = version;
      const result = await app.updateModelContext({content});
      const updateId = contextUpdateId(result);
      if (updateId) {
        ownContextUpdates.add(updateId);
        if (ownContextUpdates.size > 32) ownContextUpdates.delete(ownContextUpdates.values().next().value);
      }
    })
      .then(() => status?.(''))
      .catch(error => {
        if (contextJSON === json) contextJSON = undefined;
        status?.('Viewer context could not be shared: ' + error.message);
        throw error;
      }).finally(() => {
        writesPending--;
        if (!writesPending && deferredHostContext) {
          const deferred = deferredHostContext;
          deferredHostContext = undefined;
          if (deferred.version === writeVersion) transport.hostContext(deferred.value);
        }
      });
    void contextWrite.catch(() => {});
    return contextWrite;
  }
  const transport = {
    get reportId() {return reportId;},
    get closed() {return closed;},
    async pause() {
      viewingBlock = null;
      const clearing = context(null);
      closed = true;
      generation++;
      await clearing?.catch(() => {});
    },
    hostContext(value) {
      // Each content block is independently removable in supporting hosts.
      // Ignore echoes while our serialized write is in flight; they describe an
      // earlier snapshot and must not erase a newer local click.
      if (!hasAttachedContext(value)) return;
      const attached = attachedContext(value);
      if (ownContextUpdates.has(attached?.updateId)) return;
      if (writesPending) {
        if (sendingVersion === writeVersion) deferredHostContext = {value, version:writeVersion};
        return;
      }
      const texts = new Set((attached?.content || []).filter(b => b.type === 'text').map(b => b.text));
      const retained = contextItems.filter(item => texts.has(item.block.text));
      const selectionRemoved = retained.length !== contextItems.length;
      const viewRemoved = viewingBlock && !texts.has(viewingBlock.text);
      if (!selectionRemoved && !viewRemoved) return;
      // Host consumption clears attachments, not our remembered current tab.
      contextItems = retained;
      contextJSON = JSON.stringify([...(viewingBlock && !viewRemoved ? [viewingBlock] : []), ...retained.map(item => item.block)]);
      if (selectionRemoved) selectionChanged?.(retained.map(item => item.value));
    },
    async activate(id) {
      if (disposed) throw new Error('Viewer has closed');
      generation++;
      viewingBlock = null;
      closed=false;reportId = id; cached = undefined; contextJSON = undefined;
      await context(null)?.catch(() => {});
    },
    async request(route) {
      if(route === 'session') return state();
      throw new Error('Unsupported viewer operation: '+route);
    },
    async asset(asset_id,revision) {
      return JSON.parse((await resource(`specdeck://reports/${reportId}/assets/${encodeURIComponent(asset_id)}/${revision}`)).text);
    },
    async table(dataset_id,revision,offset=0) {
      try {return JSON.parse((await resource(`specdeck://reports/${reportId}/tables/${encodeURIComponent(dataset_id)}/${revision}/${offset}`)).text);}
      catch(error){throw readError(error);}
    },
    async fetch(route, {signal} = {}) {
      const match = /^api\/arrays\/([^/]+)\/(x|y|z)\?revision=(.+)$/.exec(route);
      if(!match) throw new Error('Unknown array request');
      const [,encodedId, axis, revision] = match, id = decodeURIComponent(encodedId), selected = reportId;
      const length = cached.datasets.find(d => d.id === id)?.lengths[axis];
      if(!Number.isSafeInteger(length)) throw new Error('Missing array metadata');
      const bytes = new Uint8Array(length * 8);
      // Bounded chunks retain full float64 precision. Limit in-flight resources.
      let cursor = 0;
      async function worker() {
        while(cursor < length) {
          const offset = cursor, count = Math.min(65536, length-offset); cursor += count;
          signal?.throwIfAborted();
          const part = await resource(`specdeck://reports/${selected}/arrays/${encodedId}/${axis}/${revision}/${offset}/${count}`, signal);
          const binary = atob(part.blob);
          if(binary.length !== count * 8) throw new Error('Incomplete array chunk');
          for(let i=0;i<binary.length;i++) bytes[offset*8+i]=binary.charCodeAt(i);
        }
      }
      await Promise.all(Array.from({length:Math.min(4,Math.ceil(length/65536))}, worker));
      return {ok:true, arrayBuffer:async () => bytes.buffer};
    },
    canAddReportToChat() {
      return canAddReportToChat(app);
    },
    async addReportToChat(report) {
      if (disposed) throw new Error('Viewer has closed');
      if (!transport.canAddReportToChat()) throw new Error('This host does not support adding reports to a chat draft.');
      // A draft item persists independently of temporary viewer selections.
      // Never fall back to sending a message if draft insertion is unavailable.
      const result = await app.sendMessage(reportDraftMessage(report, icon));
      if (result?.isError) throw new Error('The report could not be added to the chat draft.');
    },
    context,
    viewContext(value) {
      if (closed || disposed || !app.getHostCapabilities()?.updateModelContext) return;
      viewingBlock = value ? {
        type: 'text',
        text: 'Last active SpecDeck view\n' + JSON.stringify({
          report_id: reportId, title: value.title, view_id: value.view_id,
          view_title: value.view_title, group_path: value.group_path, revision: value.revision,
          ...backgroundContext(value.context),
        }),
        _meta: contextMetadata('Viewing: ' + [value.title, ...(value.group_path || []), value.view_title].join(' → '), icon),
      } : null;
      return context(contextItems.map(item => item.value));
    },
    session() { return {get closed() {return closed;}, async start() {}}; },
    async dispose() {
      disposed = true;
      closed = true;
      generation++;
      await contextWrite;
    },
    note: async id => JSON.parse((await resource(`specdeck://reports/${id}/note`)).text),
    thumbnail: async id => JSON.parse((await resource(`specdeck://reports/${id}/thumbnail`)).text),
    migrationStatus: () => tool('viewer_migration_status',{}),
    migrate: action => tool('viewer_migration',{action}),
    list: args => tool('list_reports',args || {}),
    organize: args => tool('manage_library',args),
  };
  return transport;
}
