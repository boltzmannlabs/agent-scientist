import { useEffect, useReducer, useRef, useState } from 'react';
import { reconnectBackoffDelayMs, looksLikeSlashCommand, parseSlashCommand, parseCommandDispatch, JsonRpcGatewayError, type ServerRequest, type SessionResumeResult, type SessionLiveInfo, type SlashExecResult, type GatewayEvent, type ConnectionRequestPayload, type ConnectionAnswer, type ConnectionRespondResult, type SessionControlReadResult, type SessionControlSnapshot, type CommandsCatalogResult, type ConfigSetResult, type ModelOptionsResult } from '@sci/shared';
import { api } from '@/lib/api';
import { isImageFilename } from '@/components/files/FileTypeIcon';
import { GatewayClient } from '@/lib/gatewayClient';
import { chatReducer, emptyChat } from '@/lib/web-chat-state';
import { toolActivity } from '@/lib/tool-activity';
import type { SessionOwnershipResult, SessionMoveResult } from '@sci/shared';
import type { PromptQueueItem, PromptQueueResult, PromptQueueUpdate, PromptSubmitResult } from '@sci/shared';

const messageOf = (error: unknown) => error instanceof Error ? error.message : String(error);
const PERMANENT_CLIENT_ERROR_CODES = new Set([4001, 4004, 4040]);
function isPermanentClientError(error: unknown): boolean {
  if (!(error instanceof JsonRpcGatewayError)) return false;
  return (error.code !== undefined && PERMANENT_CLIENT_ERROR_CODES.has(error.code)) || /\bnot (?:found|available)\b/i.test(error.message);
}
const secretMethods = new Set(['sudo', 'secret', 'vault.unlock_prompt', 'vault.code', 'vault.save_login']);
const WEB_SLASH_SUGGESTIONS = new Set(['/side', '/compact', '/goal', '/plan', '/explain_video']);
export const chatStorageKey = (profile: string) => `sci-web-chat:${profile || 'default'}`;
export function readChatSession(profile: string): string {
  try { return sessionStorage.getItem(chatStorageKey(profile)) || ''; } catch { return ''; }
}
export function rememberSession(profile: string, id: string) {
  try { sessionStorage.setItem(chatStorageKey(profile), id); } catch { /* Private browsing can disable storage. */ }
}
interface WebChatOptions { profile: string; resume: string; cwd: string; storageKey?: string; parentSessionId?: string }

export function useWebChat({ profile, resume, cwd, storageKey = profile, parentSessionId }: WebChatOptions) {
  const [state, dispatch] = useReducer(chatReducer, emptyChat);
  const [online, setOnline] = useState(false);
  const [reconnecting, setReconnecting] = useState(false);
  const onlineRef = useRef(false);
  const markOnline = (value: boolean) => { onlineRef.current = value; setOnline(value); };
  const [loading, setLoading] = useState(true);
  const releasing = useRef(false);
  const reclaimedSession = useRef(false);
  const [storedId, setStoredId] = useState(resume);
  const [sessionId, setSessionId] = useState('');
  const [info, setInfo] = useState<SessionLiveInfo>({});
  const [control, setSessionControl] = useState<SessionControlSnapshot>({ goal: null, loop: null, heartbeat: null, revision: '', updated_at: 0 });
  const [commands, setCommands] = useState<Array<[string, string]>>([]);
  const [requests, setRequests] = useState<ServerRequest[]>([]);
  const [prefill, setPrefill] = useState('');
  const [connection, setConnection] = useState<ConnectionRequestPayload | null>(null);
  const [ownership, setOwnership] = useState<SessionOwnershipResult | null>(null);
  const [queuedMessages, setQueuedMessages] = useState<PromptQueueItem[]>([]);
  const queueRevision = useRef(-1);
  const gateway = useRef<GatewayClient | null>(null);
  const runtime = useRef('');
  const stored = useRef(resume);
  const locked = useRef(false);
  const alive = useRef(true);
  const reconnect = useRef<() => Promise<void>>(async () => {});

  useEffect(() => {
    alive.current = true;
    const gw = new GatewayClient(); gateway.current = gw;
    let cancelled = false;
    let hydrating = true;
    let connecting: Promise<void> | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | undefined;
    let retryAttempt = 0;
    let retryNeeded = false;
    function scheduleReconnect() {
      if (cancelled || releasing.current || reclaimedSession.current || connecting || reconnectTimer !== undefined) return;
      // Retry indefinitely, with a bounded delay rather than a bounded attempt count.
      const delay = reconnectBackoffDelayMs(retryAttempt++, { baseDelayMs: 1000, capMs: 30_000, jitter: false });
      reconnectTimer = setTimeout(() => { reconnectTimer = undefined; void connect(); }, delay);
    }
    const buffered: GatewayEvent[] = [];
    function event(ev: GatewayEvent) {
      if (hydrating) { buffered.push(ev); return; }
      const reclaimed = ev.payload as { session_id?: string; reason?: string } | undefined;
      if (ev.type === 'session.reclaimed' && reclaimed?.reason === 'moved' && reclaimed.session_id === runtime.current) {
        reclaimedSession.current = true;
        if (reconnectTimer !== undefined) { clearTimeout(reconnectTimer); reconnectTimer = undefined; }
        locked.current = false;
        setRequests([]);
        setConnection(null);
        dispatch({ type: 'complete' });
        return;
      }
      if (ev.session_id !== runtime.current) return;
      const p = (ev.payload || {}) as Record<string, unknown>;
      const text = typeof p.text === 'string' ? p.text : '';
      const handlers: Record<string, () => void> = {
        'prompt.queue.update': () => {
          const update = p as unknown as PromptQueueUpdate;
          if (update.revision <= queueRevision.current) return;
          queueRevision.current = update.revision;
          setQueuedMessages(update.items);
          if (update.started) { locked.current = true; dispatch({ type: 'user', text: update.started.text }); }
        },
        'message.delta': () => dispatch({ type: 'delta', text }),
        'message.interim': () => dispatch({ type: 'interim', text }),
        'message.complete': () => { locked.current = false; dispatch({ type: 'complete', text, status: String(p.status || ''), error: String(p.error || p.failure_reason || p.warning || '') }); },
        'tool.start': () => dispatch({ type: 'tool', ...toolActivity(p, true) }),
        'tool.complete': () => dispatch({ type: 'tool', ...toolActivity(p, false) }),
        'tool.generating': () => dispatch({ type: 'status', text: `Preparing ${String(p.name)}…` }),
        'status.update': () => dispatch({ type: 'status', text }),
        'session.info': () => setInfo(prev => ({ ...prev, ...p })),
        'session.control.update': () => { if (p.control && typeof p.control === 'object') setSessionControl(p.control as SessionControlSnapshot); },
        'error': () => { locked.current = false; dispatch({ type: 'error', text: String(p.message || 'The request failed.') }); },
        'notice': () => dispatch({ type: 'notice', text: String(p.message || '') }),
        'connection.request': () => setConnection(p as unknown as ConnectionRequestPayload),
        'connection.update': () => setConnection(prev => p.settled ? null : prev ? { ...prev, ...p } : null),
        'request.cancel': () => setRequests(prev => prev.filter(r => r.id !== p.id && r.id !== p.request_id)),
      };
      handlers[ev.type]?.();
    }
    const subscriptions = [
      gw.onAny(event),
      gw.onState(connection => {
        if (cancelled || releasing.current) return;
        if (connection === 'closed' || connection === 'error') {
          markOnline(false); setLoading(false); setReconnecting(true);
          if (!retryNeeded) dispatch({ type: 'notice', text: 'Connection lost. Waiting for the backend and reconnecting automatically. Work may still be running; your message will not be resent.' });
          retryNeeded = true;
          setRequests([]);
          scheduleReconnect();
        }
      }),
      gw.onRequest(request => {
        if (cancelled || (!hydrating && request.params.session_id !== runtime.current)) return false;
        if (!['approval', 'clarify'].includes(request.method) && !secretMethods.has(request.method)) {
          request.fail(-32601, `This browser does not support the ${request.method} interaction.`);
          dispatch({ type: 'notice', text: `The ${request.method} interaction is unavailable in this browser. No approval was granted.` });
          return true;
        }
        setRequests(prev => [...prev.filter(r => r.id !== request.id), request]);
        return true;
      }),
    ];
    async function connectOnce() {
      setLoading(true); markOnline(false); setReconnecting(false); setOwnership(null); hydrating = true; queueRevision.current = -1;
      reclaimedSession.current = false;
      buffered.splice(0);
      function stopForOwnership(nextOwner: SessionOwnershipResult) {
        runtime.current = ''; setSessionId(''); buffered.splice(0);
        setOwnership(nextOwner); hydrating = false; retryNeeded = false; retryAttempt = 0; setReconnecting(false);
      }
      try {
        await gw.connect();
        if (cancelled) { gw.close(); return; }
        const resuming = Boolean(stored.current);
        let autoClaimed = false;
        let owner: SessionOwnershipResult | null = null;
        if (resuming) {
          try {
            owner = await gw.request<SessionOwnershipResult>('session.ownership', { profile, session_id: stored.current });
          } catch (ownershipError) {
            if (ownershipError instanceof JsonRpcGatewayError && ownershipError.code === -32601) {
              owner = null;
            } else if (isPermanentClientError(ownershipError)) {
              if (!cancelled) {
                runtime.current = ''; setSessionId(''); buffered.splice(0);
                hydrating = false; retryNeeded = false; retryAttempt = 0; setReconnecting(false);
                dispatch({ type: 'error', text: messageOf(ownershipError) });
              }
              return;
            } else {
              throw ownershipError;
            }
          }
          if (cancelled) return;
          if (owner) {
            stored.current = owner.session_id || stored.current;
            if (owner.status === 'elsewhere') {
              if (owner.movable) {
                try {
                  await gw.request<SessionMoveResult>('session.move', {
                    session_id: stored.current,
                    profile,
                    owner_lease_id: owner.lease_id,
                    confirm: true,
                    ...(owner.control_token ? { owner_control_token: owner.control_token } : {}),
                    stop_running: false,
                  });
                  autoClaimed = true;
                } catch {
                  if (!cancelled) stopForOwnership(owner);
                  return;
                }
              } else {
                // Non-movable holder (e.g. terminal CLI or desktop app): show the holder
                // notice and stop instead of attempting session.resume or auto-reconnecting.
                stopForOwnership(owner);
                return;
              }
            }
          }
        }
        const method = resuming ? 'session.resume' : parentSessionId ? 'session.branch_stored' : 'session.create';
        const resumeParams = {
          profile, source: 'web', close_on_disconnect: false,
          ...(resuming ? { claim_ownership: true, ...(autoClaimed ? { auto_continue: false } : {}) } : {}),
          ...(parentSessionId && !resuming ? { parent_session_id: parentSessionId, side_conversation: true } : {}),
          ...(stored.current ? { session_id: stored.current } : cwd ? { cwd } : {}),
        };
        let result: SessionResumeResult;
        try {
          result = await gw.request<SessionResumeResult>(method, resumeParams);
        } catch (resumeError) {
          const details = resumeError instanceof JsonRpcGatewayError ? resumeError.data as { ownership?: SessionOwnershipResult } | undefined : undefined;
          if (resuming && details?.ownership?.status === 'elsewhere') {
            if (details.ownership.movable && !autoClaimed) {
              try {
                await gw.request<SessionMoveResult>('session.move', {
                  session_id: stored.current,
                  profile,
                  owner_lease_id: details.ownership.lease_id,
                  confirm: true,
                  ...(details.ownership.control_token ? { owner_control_token: details.ownership.control_token } : {}),
                  stop_running: false,
                });
              } catch {
                if (!cancelled) stopForOwnership(details.ownership);
                return;
              }
              try {
                result = await gw.request<SessionResumeResult>(method, { ...resumeParams, auto_continue: false });
              } catch (retryError) {
                const retryDetails = retryError instanceof JsonRpcGatewayError ? retryError.data as { ownership?: SessionOwnershipResult } | undefined : undefined;
                if (retryError instanceof JsonRpcGatewayError && (retryError.code === 4090 || retryDetails?.ownership?.status === 'elsewhere')) {
                  if (!cancelled) stopForOwnership(retryDetails?.ownership ?? details.ownership);
                  return;
                }
                throw retryError;
              }
            } else {
              stopForOwnership(details.ownership);
              return;
            }
          } else if (resuming && resumeError instanceof JsonRpcGatewayError && resumeError.code === 4090 && owner) {
            stopForOwnership(details?.ownership ?? owner);
            return;
          } else {
            throw resumeError;
          }
        }
        if (cancelled) { gw.close(); return; }
        runtime.current = result.session_id;
        setSessionId(result.session_id);
        stored.current = result.stored_session_id || result.session_key || stored.current;
        setStoredId(stored.current);
        // Empty drafts have no durable DB row; do not restore one after a server restart.
        rememberSession(storageKey, resuming ? stored.current : '');
        setInfo(result.info);
        void gw.request<SessionControlReadResult>('session.control.read', { profile, session_id: runtime.current }).then(snapshot => setSessionControl(snapshot.control)).catch(() => {});
        void gw.request<CommandsCatalogResult>('commands.catalog', { profile, session_id: runtime.current }).then(catalog => {
          const pairs = (catalog.pairs || []).filter(pair => pair.length >= 1);
          const suggestions = pairs
            .filter(pair => WEB_SLASH_SUGGESTIONS.has(String(pair[0]).toLowerCase()))
            .map(pair => [pair[0], pair[1] || ''] as [string, string]);
          // The command registry exposes /compact as an alias of /compress, so
          // add the requested web-facing alias while preserving its native dispatch.
          const compress = pairs.find(pair => String(pair[0]).toLowerCase() === '/compress');
          if (compress && !suggestions.some(([name]) => name.toLowerCase() === '/compact')) {
            suggestions.push(['/compact', compress[1] || '']);
          }
          setCommands(suggestions.sort(([left], [right]) => left.localeCompare(right)));
        }).catch(() => {});
        setConnection(result.pending_connection || null);
        setRequests(prev => prev.filter(r => r.params.session_id === runtime.current));
        locked.current = Boolean(result.running || result.inflight?.streaming);
        dispatch({ type: 'hydrate', messages: result.messages || [], stream: result.inflight?.assistant,
          busy: locked.current, error: result.inflight?.error || result.info.credential_warning || '' });
        // The server owns this queue; reconnect never resubmits its messages.
        void gw.request<PromptQueueResult>('prompt.queue', { profile, session_id: runtime.current }).then(queued => {
          if (!cancelled && queued.revision >= queueRevision.current) {
            queueRevision.current = queued.revision; setQueuedMessages(queued.items || []);
          }
        }).catch(() => { if (!cancelled) dispatch({ type: 'notice', text: 'Queued messages could not be loaded. Reconnect to check them.' }); });
        hydrating = false;
        // Resume's transcript/inflight snapshot supersedes replayed token chunks.
        // Full completion events still settle a turn that finished during hydration.
        buffered.splice(0).filter(ev => !ev.replayed && !['message.delta', 'message.interim'].includes(ev.type)).forEach(event);
        if (gw.connectionState === 'closed' || gw.connectionState === 'error') throw new Error('Connection closed while restoring the conversation.');
        retryNeeded = false; retryAttempt = 0; setReconnecting(false); markOnline(true);
      } catch (error) {
        if (!cancelled) {
          retryNeeded = true; setReconnecting(true);
          dispatch({ type: 'error', text: `Waiting for the backend; reconnecting automatically. ${messageOf(error)}` });
        }
      } finally { if (!cancelled) setLoading(false); }
    }
    function connect(): Promise<void> {
      if (cancelled || releasing.current) return Promise.resolve();
      if (connecting) return connecting;
      if (reconnectTimer !== undefined) { clearTimeout(reconnectTimer); reconnectTimer = undefined; }
      connecting = connectOnce().finally(() => {
        connecting = null;
        if (retryNeeded) scheduleReconnect();
      });
      return connecting;
    }
    reconnect.current = connect;
    void connect();
    return () => {
      cancelled = true; alive.current = false;
      if (reconnectTimer !== undefined) clearTimeout(reconnectTimer);
      subscriptions.forEach(unsubscribe => unsubscribe());
      gw.close(); gateway.current = null;
    };
    // A keyed ChatConversation owns exactly one profile and initial resume target.
  }, [profile, resume, cwd, storageKey, parentSessionId]);

  async function send(text: string, images: File[] = [], queued = false): Promise<boolean> {
    if (reclaimedSession.current) {
      reclaimedSession.current = false;
      await reconnect.current();
    }
    const gw = gateway.current;
    if (!gw || !onlineRef.current || releasing.current || (locked.current && !queued) || !runtime.current) return false;
    if (!queued) locked.current = true;
    setPrefill('');
    if (!queued) dispatch({ type: 'user', text });
    const params = { session_id: runtime.current, profile };
    try {
      let prompt = text;
      if (/^\/explain_video(?:\s|$)/i.test(text)) {
        if (queued) throw new Error('Start the video review after the current response.');
        const review = await gw.request<{ seed: string | null; message: string }>(
          'plugin.boltzmann.video.review', { ...params, direction: text.slice('/explain_video'.length).trim() }, 720_000);
        if (!alive.current) return false;
        if (!review.seed) {
          locked.current = false;
          dispatch({ type: 'complete', text: review.message });
          return true;
        }
        prompt = review.seed;
      } else if (looksLikeSlashCommand(text)) {
        if (queued) throw new Error('Slash commands cannot be queued. Send the command after the current response.');
        let response: SlashExecResult;
        try { response = await gw.request<SlashExecResult>('slash.exec', { ...params, command: text }); }
        catch (error) {
          if (!(error instanceof JsonRpcGatewayError) || error.code !== 4018) throw error;
          response = await gw.request<SlashExecResult>('command.dispatch', { ...params, ...parseSlashCommand(text) });
        }
        if (!alive.current) return false;
        const action = parseCommandDispatch(response);
        if (action?.type === 'prefill') {
          setPrefill(action.message); locked.current = false;
          dispatch({ type: 'complete', text: action.notice || 'Complete the request below, then send it.' }); return true;
        }
        if (action?.type === 'send' || action?.type === 'skill') prompt = action.message || text;
        else {
          locked.current = false;
          dispatch({ type: 'complete', text: response.output || response.message || response.notice || response.warning || (action?.type === 'alias' ? `Use ${action.target} to continue.` : 'Command completed.') });
          return true;
        }
      }
      const attachedPaths: string[] = [];
      for (const file of images) {
        const isImg = file.type.startsWith('image/') || isImageFilename(file.name);
        if (isImg) {
          const encoded = await new Promise<string>((resolve, reject) => {
            const reader = new FileReader(); reader.onload = () => resolve(String(reader.result).split(',')[1]);
            reader.onerror = () => reject(new Error(`Could not read ${file.name}`)); reader.readAsDataURL(file);
          });
          if (!alive.current) return false;
          await gw.request('image.attach_bytes', { ...params, filename: file.name, content_base64: encoded });
        } else {
          let dir = cwd;
          if (!dir) {
            const listing = await api.listFiles(undefined, { profile });
            dir = listing.path;
          }
          if (!alive.current) return false;
          const targetPath = `${dir.replace(/[/\\]+$/, '')}/${file.name}`;
          const uploaded = await api.uploadFile(targetPath, file, true);
          if (!alive.current) return false;
          attachedPaths.push(uploaded.path || targetPath);
        }
      }
      if (attachedPaths.length > 0) {
        const prefix = attachedPaths.map(path => `[Attached file: ${path}]`).join('\n');
        prompt = prompt ? `${prefix}\n\n${prompt}` : prefix;
      }
      if (!alive.current) return false;
      // Persist the target before delivery so refresh during a pending request
      // resumes this conversation instead of silently creating another one.
      rememberSession(storageKey, stored.current);
      const result = await gw.request<PromptSubmitResult>('prompt.submit', { ...params, text: prompt, surface: 'web', ...(queued ? { queued: true } : {}) });
      if (queued && result.status === 'streaming') { locked.current = true; dispatch({ type: 'queued', text: prompt }); }
      return true;
    } catch (error) {
      if (alive.current) {
        if (queued) dispatch({ type: 'notice', text: `Message was not queued: ${messageOf(error)}. The active response is still running.` });
        else {
          markOnline(false);
          dispatch({ type: 'error', text: `${messageOf(error)} Reconnect to verify the conversation before sending again. No automatic retry was attempted.` });
        }
      }
      return false;
    }
  }
  async function changeQueued(item: PromptQueueItem, text?: string) {
    const gw = gateway.current;
    const sid = runtime.current;
    if (!gw || !online || !sid || releasing.current) throw new Error('Reconnect before changing queued messages.');
    const result = await gw.request<PromptQueueResult>('prompt.queue', {
      session_id: sid, profile, action: text === undefined ? 'delete' : 'edit',
      item_id: item.id, expected_text: item.text, ...(text === undefined ? {} : { text }),
    });
    if (alive.current && gw === gateway.current && sid === runtime.current && result.revision >= queueRevision.current) {
      queueRevision.current = result.revision; setQueuedMessages(result.items);
    }
  }
  async function steer(text: string): Promise<boolean> {
    const gw = gateway.current;
    if (!gw || !online || releasing.current || !runtime.current || !locked.current) return false;
    try {
      const result = await gw.request<{ status: string }>('session.steer', { session_id: runtime.current, profile, text });
      if (result.status === 'rejected') { dispatch({ type: 'notice', text: 'The active response could not be steered. Your message was not applied.' }); return false; }
      dispatch({ type: 'queued', text: `/steer ${text}` });
      return true;
    } catch (error) { dispatch({ type: 'notice', text: `Steer failed: ${messageOf(error)}` }); return false; }
  }
  async function setChatControl(key: 'yolo' | 'fast' | 'reasoning', value: string) {
    const gw = gateway.current;
    if (!gw || !online || !runtime.current) return;
    try {
      const result = await gw.request<{ info?: SessionLiveInfo }>('config.set', { profile, session_id: runtime.current, key, value, scope: 'session' });
      if (result.info) setInfo(prev => ({ ...prev, ...result.info }));
      if (key === 'yolo') setInfo(prev => ({ ...prev, yolo: value !== 'off' }));
      if (key === 'fast') setInfo(prev => ({ ...prev, fast: value === 'fast' }));
      if (key === 'reasoning') setInfo(prev => ({ ...prev, reasoning_effort: value }));
    } catch (error) { dispatch({ type: 'notice', text: `${key} setting was not changed: ${messageOf(error)}` }); }
  }
  async function getModelOptions(options?: { refresh?: boolean }) {
    const gw = gateway.current;
    if (!gw || !online || !runtime.current) throw new Error('Chat is not connected. Reconnect before choosing a model.');
    return gw.request<ModelOptionsResult>('model.options', {
      profile, session_id: runtime.current, include_unconfigured: true, refresh: Boolean(options?.refresh),
    });
  }
  async function setModel(provider: string, model: string, confirmExpensiveModel = false, persistGlobal = false, reasoningEffort?: string): Promise<ConfigSetResult> {
    const gw = gateway.current;
    if (!gw || !online || !runtime.current) throw new Error('Chat is not connected. Reconnect before changing the model.');
    const result = await gw.request<ConfigSetResult>('config.set', {
      profile, session_id: runtime.current, key: 'model',
      value: `${model} --provider ${provider}${persistGlobal ? ' --global' : ''}${reasoningEffort ? ` --reasoning ${reasoningEffort}` : ''}`, confirm_expensive_model: confirmExpensiveModel,
    });
    if (!result.confirm_required && !result.deferred) setInfo(prev => ({ ...prev, model: String(result.value || model), provider,
      ...(reasoningEffort ? { reasoning_effort: reasoningEffort } : {}) }));
    return result;
  }
  async function controlAction(action: string) {
    const gw = gateway.current;
    if (!gw || !online || !runtime.current) return;
    try { const result = await gw.request<{ control: SessionControlSnapshot }>('session.control', { profile, session_id: runtime.current, action }); setSessionControl(result.control); }
    catch (error) { dispatch({ type: 'notice', text: `Control action failed: ${messageOf(error)}` }); }
  }
  async function stop() {
    try {
      dispatch({ type: 'status', text: 'Stopping…' });
      const result = await gateway.current?.request<{ status: string }>('session.interrupt', { session_id: runtime.current, profile });
      if (result?.status === 'not_interrupted') {
        locked.current = false;
        dispatch({ type: 'complete' });
        dispatch({ type: 'notice', text: 'There is no active response to stop.' });
      }
    } catch (error) {
      dispatch({ type: 'status', text: 'Stop not confirmed' });
      dispatch({ type: 'notice', text: `Could not confirm stopping: ${messageOf(error)}` });
    }
  }
  function answer(request: ServerRequest, result: Record<string, unknown>) {
    if (!online) return;
    request.respond(result);
    setRequests(prev => prev.filter(r => r.id !== request.id));
  }
  async function answerConnection(result: ConnectionAnswer) {
    if (!online || !connection) throw new Error('Reconnect before answering.');
    const response = await gateway.current!.request<ConnectionRespondResult>('connection.respond', {
      profile, owner: { type: 'session', session_id: runtime.current }, op_id: connection.op_id, result,
    });
    if (response.settled) setConnection(null);
  }
  return { connection, answerConnection, ownership, queuedMessages, changeQueued, setPrefill, state, online, reconnecting, loading, storedId, sessionId, info, control, commands, requests, prefill, send, steer, setControl: setChatControl, getModelOptions, setModel, controlAction, stop, answer, reconnect: () => {
    releasing.current = false; return reconnect.current();
  } };
}
