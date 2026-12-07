// @vitest-environment jsdom
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { MemoryRouter, useLocation } from 'react-router';
import { beforeEach, afterEach, expect, it, vi } from 'vitest';
import type { GatewayEvent, ServerRequest } from '@sci/shared';
import { JsonRpcGatewayError } from '@sci/shared';
import { ProfileContext } from '@/contexts/profile-context';
import { PageHeaderContext } from '@/contexts/page-header-context';
import { ProfileProvider } from '@/contexts/ProfileProvider';
import { useProfileScope } from '@/contexts/useProfileScope';
import { api, setManagementProfile } from '@/lib/api';

const instances: FakeGateway[] = [];
let configureGateway: ((gateway: FakeGateway) => void) | undefined;
class FakeGateway {
  eventHandlers = new Set<(event: GatewayEvent) => void>();
  requestHandlers = new Set<(request: ServerRequest) => unknown>();
  stateHandlers = new Set<(state: string) => void>();
  closed = false;
  sessionId = '';
  connect = vi.fn(async () => {});
  request = vi.fn(async (method: string, params: Record<string, unknown>): Promise<Record<string, unknown>> => {
    if (method === 'session.create' || method === 'session.resume' || method === 'session.branch_stored') {
      this.sessionId = `${method === 'session.branch_stored' ? 'side' : 'runtime'}-${params.profile}`;
      return { session_id: this.sessionId, stored_session_id: `${method === 'session.branch_stored' ? 'side-stored' : 'stored'}-${params.profile}`, messages: [],
        info: { model: `model-${params.profile}` }, message_count: 0 };
    }
    if (method === 'model.options') return { model: `model-${params.profile}`, provider: 'boltzmann_models', providers: [
      { slug: 'boltzmann_models', name: 'Boltzmann models', models: ['qwen', 'glm', 'discoveryrsi'], is_current: true,
        capabilities: { discoveryrsi: { fast: false, reasoning: true, supported_efforts: ['low', 'medium', 'high'], can_disable_reasoning: false } } },
    ] };
    if (method === 'commands.catalog') return { pairs: [
      ['/plan', 'Prepare a plan without implementing changes'],
      ['/explain_video', 'Create a narrated research video'],
    ] };
    if (method === 'prompt.queue') return { items: [], revision: 0 };
    if (method === 'session.ownership') return { status: 'available', session_id: params.session_id, lease_id: '', movable: false };
    if (method === 'session.move') return { status: 'released' };
    return { status: 'streaming' };
  });
  constructor() { instances.push(this); configureGateway?.(this); }
  onAny = (handler: (event: GatewayEvent) => void) => { this.eventHandlers.add(handler); return () => { this.eventHandlers.delete(handler); }; };
  onState = (handler: (state: string) => void) => { this.stateHandlers.add(handler); return () => { this.stateHandlers.delete(handler); }; };
  onRequest = (handler: (request: ServerRequest) => unknown) => { this.requestHandlers.add(handler); return () => { this.requestHandlers.delete(handler); }; };
  close = () => { this.closed = true; };
  emit = (type: string, payload: unknown, profile = 'a') => this.eventHandlers.forEach(h => h({ type, payload, session_id: this.sessionId || `runtime-${profile}` } as GatewayEvent));
}
vi.mock('@/lib/gatewayClient', () => ({ GatewayClient: class { constructor() { return new FakeGateway(); } } }));
vi.mock('@/components/ChatSessionList', () => ({ ChatSessionList: () => <div>Conversation history</div> }));
import ChatPage from './ChatPage';
let root: Root; let container: HTMLDivElement;
const headers = { setTitle: vi.fn(), setEnd: vi.fn(), setAfterTitle: vi.fn() };
async function render(profile = 'a', active = true) {
  await act(async () => root.render(<MemoryRouter><ProfileContext.Provider value={{ profile, currentProfile: 'a', profiles: ['a', 'b'], setProfile: vi.fn() }}>
    <PageHeaderContext.Provider value={headers}><ChatPage isActive={active} /></PageHeaderContext.Provider>
  </ProfileContext.Provider></MemoryRouter>));
}
function surface(): HTMLElement {
  return container.querySelector<HTMLElement>('.chat-side-surface:not([hidden]), .chat-main-surface:not([hidden])') || container;
}
async function fill(text: string) {
  const field = surface().querySelector('.chat-composer textarea') as HTMLTextAreaElement;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!.call(field, text);
    field.dispatchEvent(new Event('input', { bubbles: true }));
  });
}
async function click(label: string) {
  const button = Array.from(container.querySelectorAll<HTMLButtonElement>(`[aria-label="${label}"]`)).find(element => !element.closest('[hidden]'))!;
  await act(async () => button.click());
}
beforeEach(() => {
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
  vi.stubGlobal('localStorage', { getItem: () => null, setItem: vi.fn(), removeItem: vi.fn() });
  instances.length = 0; configureGateway = undefined; sessionStorage.clear();
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  container = document.createElement('div'); document.body.append(container); root = createRoot(container);
});
afterEach(async () => { await act(async () => root.unmount()); container.remove(); setManagementProfile(''); delete window.__HERMES_DASHBOARD_PROFILE__; vi.restoreAllMocks(); vi.unstubAllGlobals(); vi.useRealTimers(); });

it('waits through a prolonged backend outage and resumes without resending a submitted prompt', async () => {
  vi.useFakeTimers();
  let backendReady = false;
  configureGateway = gw => { gw.connect.mockImplementation(async () => {
    if (!backendReady) throw new Error('WebSocket connection failed');
  }); };
  await render(); const gw = instances[0];
  for (let attempt = 0; attempt < 40; attempt++) {
    await act(async () => { await vi.advanceTimersByTimeAsync(30_000); });
  }
  expect(gw.connect.mock.calls.length).toBeGreaterThan(40);
  expect(gw.request).not.toHaveBeenCalled();
  expect(container.textContent).toContain('Waiting for the backend');
  backendReady = true;
  await act(async () => { await vi.advanceTimersByTimeAsync(30_000); });
  await fill('Only submit once'); await click('Send message');
  backendReady = false;
  await act(async () => {
    gw.stateHandlers.forEach(handler => handler('closed'));
    gw.stateHandlers.forEach(handler => handler('error'));
  });
  const attempts = gw.connect.mock.calls.length;
  await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
  expect(gw.connect).toHaveBeenCalledTimes(attempts + 1);
  backendReady = true;
  await act(async () => { await vi.advanceTimersByTimeAsync(30_000); });
  expect(gw.request.mock.calls.filter(([method]) => method === 'prompt.submit')).toHaveLength(1);
  expect(gw.request).toHaveBeenCalledWith('session.resume', expect.objectContaining({ profile: 'a', session_id: 'stored-a' }));
  const recoveredAttempts = gw.connect.mock.calls.length;
  await act(async () => { await vi.advanceTimersByTimeAsync(120_000); });
  expect(gw.connect).toHaveBeenCalledTimes(recoveredAttempts);
});

it('cancels automatic reconnect on unmount and after chat ownership moves away', async () => {
  vi.useFakeTimers();
  await render(); const gw = instances[0];
  await act(async () => {
    gw.stateHandlers.forEach(handler => handler('closed'));
    gw.emit('session.reclaimed', { session_id: 'runtime-a', reason: 'moved' });
    await vi.advanceTimersByTimeAsync(120_000);
  });
  expect(gw.connect).toHaveBeenCalledTimes(1);
  expect(container.textContent).toContain('Read-only in this window');
  // A separately mounted chat with an unavailable backend must release its timer too.
  configureGateway = candidate => { candidate.connect.mockRejectedValue(new Error('Backend unavailable')); };
  await render('b'); const other = instances.at(-1)!;
  const attempts = other.connect.mock.calls.length;
  await act(async () => root.render(null));
  await act(async () => { await vi.advanceTimersByTimeAsync(120_000); });
  expect(other.connect).toHaveBeenCalledTimes(attempts);
  expect(other.closed).toBe(true);
});

it('keeps queued prompts collapsed and edits or deletes them without resubmitting the active request', async () => {
  let items: Array<{ id: string; text: string; editable: boolean }> = [];
  let revision = 0;
  configureGateway = gw => {
    const base = gw.request.getMockImplementation()!;
    gw.request.mockImplementation(async (method, params) => {
      if (method === 'prompt.submit' && params.queued) {
        items = [...items, { id: `q-${revision}`, text: String(params.text), editable: true }];
        gw.emit('prompt.queue.update', { items, revision: ++revision });
        return { status: 'queued' };
      }
      if (method === 'prompt.queue') {
        if (params.action === 'edit') items = items.map(item => item.id === params.item_id ? { ...item, text: String(params.text) } : item);
        if (params.action === 'delete') items = items.filter(item => item.id !== params.item_id);
        if (params.action) gw.emit('prompt.queue.update', { items, revision: ++revision });
        return { items, revision };
      }
      return base(method, params);
    });
  };
  await render(); const gw = instances[0];
  await fill('Running question'); await click('Send message');
  await fill('Follow-up one'); await click('Queue message');
  await fill('Follow-up two'); await click('Queue message');
  const panel = surface().querySelector<HTMLDetailsElement>('.chat-queue')!;
  expect(panel.open).toBe(false);
  expect(panel.querySelector('summary')?.textContent).toContain('Queued messages (2)');
  expect(surface().querySelector('.chat-transcript')?.textContent || '').not.toContain('Follow-up one');
  await act(async () => panel.querySelector('summary')!.click());
  expect(panel.open).toBe(true);
  await click('Edit queued message: Follow-up one');
  const editor = panel.querySelector<HTMLTextAreaElement>('textarea')!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!.call(editor, 'Revised follow-up');
    editor.dispatchEvent(new Event('input', { bubbles: true }));
  });
  await act(async () => Array.from(panel.querySelectorAll('button')).find(button => button.textContent === 'Save')!.click());
  await click('Delete queued message: Follow-up two');
  expect(items.map(item => item.text)).toEqual(['Revised follow-up']);
  expect(gw.request.mock.calls.filter(([method]) => method === 'prompt.submit')).toHaveLength(3);
  expect(gw.request.mock.calls).toContainEqual(['prompt.queue', {
    session_id: 'runtime-a', profile: 'a', action: 'edit', item_id: 'q-0', expected_text: 'Follow-up one', text: 'Revised follow-up',
  }]);
  await act(async () => {
    gw.emit('message.complete', { text: 'First answer' });
    gw.emit('prompt.queue.update', { items: [], revision: ++revision, started: items[0] });
  });
  expect(surface().querySelector('.chat-queue')).toBeNull();
  expect(surface().textContent).toContain('Revised follow-up');
  // An old queue response/event must not put the claimed prompt back in the list.
  await act(async () => gw.emit('prompt.queue.update', { items, revision: revision - 1 }));
  expect(surface().querySelector('.chat-queue')).toBeNull();
});

it('sends one prompt, renders streamed text once, and requires explicit approval without leaking secrets into history', async () => {
  await render(); const gw = instances[0];
  expect(container.querySelector('.xterm')).toBeNull();
  await fill('Explain evidence'); await click('Send message');
  expect(gw.request.mock.calls.filter(([method]) => method === 'prompt.submit')).toEqual([
    ['prompt.submit', { session_id: 'runtime-a', profile: 'a', text: 'Explain evidence', surface: 'web' }],
  ]);
  await act(async () => { gw.emit('message.delta', { text: 'Evidence is ' }); gw.emit('message.delta', { text: 'observable.' }); });
  expect(surface().textContent).toContain('Evidence is observable.');
  const respond = vi.fn();
  const approval: ServerRequest = { id: 'srq-1', method: 'approval', params: { session_id: 'runtime-a', description: 'Run fixture?', choices: ['once', 'deny'] }, respond, fail: vi.fn() };
  await act(async () => gw.requestHandlers.forEach(h => h(approval)));
  expect(respond).not.toHaveBeenCalled();
  await act(async () => (Array.from(container.querySelectorAll('button')).find(b => b.textContent === 'Allow once')!).click());
  expect(respond).toHaveBeenCalledWith({ choice: 'once' });
  await act(async () => gw.requestHandlers.forEach(h => h({ ...approval, id: 'srq-2', method: 'secret', params: { session_id: 'runtime-a', prompt: 'API key' } })));
  expect(container.querySelector('input[type=password]')).not.toBeNull();
  await act(async () => { gw.emit('request.cancel', { id: 'srq-2' }); gw.emit('message.complete', { text: 'Evidence is observable.', status: 'complete' }); });
  expect(container.querySelectorAll('.chat-message--assistant')).toHaveLength(1);
  expect(container.querySelector('.chat-message--assistant')?.textContent).toContain('Evidence is observable.');
  expect(surface().querySelector('[aria-label="Stop response"]')).toBeNull();
  const started = instances.length;
  await render('a', false); await render('a', true);
  expect(instances).toHaveLength(started);
  expect(surface().querySelector('[role=log]')?.textContent).not.toContain('API key');
});

function ProfileProbe() {
  const { profile, setProfile } = useProfileScope();
  const location = useLocation();
  return <><output data-profile={profile} data-query={location.search} /><button onClick={() => setProfile('a')}>Return to profile A</button></>;
}

it.each(['a', 'default'])('starts /new in main from %s without resuming main’s previous chat or stopping old work', async initial => {
  window.__HERMES_DASHBOARD_PROFILE__ = 'a';
  vi.spyOn(api, 'getProfiles').mockResolvedValue({ profiles: [] });
  vi.spyOn(api, 'getActiveProfile').mockResolvedValue({ active: 'a', current: 'a' });
  sessionStorage.setItem('sci-web-chat:a', 'previous-a');
  sessionStorage.setItem('sci-web-chat:default', 'previous-main');
  await act(async () => root.render(<MemoryRouter initialEntries={[`/chat?profile=${initial}`]}><ProfileProvider>
    <PageHeaderContext.Provider value={headers}><ProfileProbe /><ChatPage /></PageHeaderContext.Provider>
  </ProfileProvider></MemoryRouter>));
  expect(instances[0].request).toHaveBeenCalledWith('session.resume', expect.objectContaining({
    profile: initial, session_id: initial === 'a' ? 'previous-a' : 'previous-main',
  }));
  const previousProfilePointer = sessionStorage.getItem('sci-web-chat:a');
  expect(container.querySelector('[aria-label="New chat"]')).toBeNull();
  const before = instances.length;
  await fill('/new'); await click('Send message');
  const fresh = instances.at(-1)!;
  expect(instances.length).toBe(before + 1);
  expect(fresh.request).toHaveBeenCalledWith('session.create', expect.objectContaining({ profile: 'default' }));
  expect(fresh.request.mock.calls.some(([method]) => method === 'session.resume')).toBe(false);
  expect(container.querySelector('output')?.dataset.profile).toBe('default');
  expect(new URLSearchParams(container.querySelector('output')?.dataset.query).get('profile')).toBe('default');
  expect(new URLSearchParams(container.querySelector('output')?.dataset.query).has('resume')).toBe(false);
  expect(sessionStorage.getItem('sci-web-chat:default')).toBe('');
  expect(sessionStorage.getItem('sci-web-chat:a')).toBe(previousProfilePointer);
  for (const gateway of instances) {
    expect(gateway.request.mock.calls.some(([method]) => ['prompt.submit', 'session.interrupt', 'session.close'].includes(method))).toBe(false);
  }
  if (initial === 'a') {
    await act(async () => Array.from(container.querySelectorAll('button')).find(button => button.textContent === 'Return to profile A')!.click());
    expect(instances.at(-1)!.request).toHaveBeenCalledWith('session.resume', expect.objectContaining({ profile: 'a', session_id: previousProfilePointer }));
  }
});

it('keeps stopping work behind an explicit confirmation and leaves the owner unchanged on cancel', async () => {
  sessionStorage.setItem('sci-web-chat:a', 'owned-chat');
  let owned = true;
  let attempts = 0;
  configureGateway = gw => {
    const base = gw.request.getMockImplementation()!;
    gw.request.mockImplementation(async (method, params) => {
      if (method === 'session.ownership') return { status: owned ? 'elsewhere' : 'available', session_id: 'owned-chat', lease_id: 'owner-lease', movable: true, supports_wait: true };
      if (method === 'session.move') {
        attempts++;
        if (attempts === 1) return { status: 'pending' };
        if (attempts === 2) throw new Error('Owner still stopping');
        owned = false; return { status: 'released', cancelled_queued: 2 };
      }
      return base(method, params);
    });
  };
    await render(); const gw = instances[0];
    expect(gw.request.mock.calls.some(([m]) => m === 'session.resume')).toBe(false);
    expect(container.querySelector('[aria-label="Close and release chat"]')).toBeNull();
    expect(document.querySelector('[role=dialog]')).toBeNull();
    const access = container.querySelector<HTMLDetailsElement>('details[aria-label="Chat access"]')!;
    expect(access.open).toBe(false);
    await act(async () => access.querySelector('summary')!.click());
    expect(access.open).toBe(true);
    expect(gw.request.mock.calls.some(([m]) => m === 'session.move')).toBe(false);
    expect(container.textContent).toContain('Open when finished');
    await act(async () => Array.from(container.querySelectorAll('button')).find(b => b.textContent === 'Stop and move…')!.click());
    const cancel = Array.from(document.querySelectorAll('button')).find(b => b.textContent === 'Keep running')!;
    expect(document.activeElement).toBe(cancel);
    expect(document.querySelector('[role=dialog]')).toBeNull();
    expect(document.body.style.overflow).not.toBe('hidden');
    await act(async () => cancel.click());
    await act(async () => access.querySelector('summary')!.click());
    expect(access.open).toBe(false);
    expect(gw.request.mock.calls.some(([m]) => m === 'session.move')).toBe(false);
    await act(async () => access.querySelector('summary')!.click());
    await act(async () => Array.from(container.querySelectorAll('button')).find(b => b.textContent === 'Stop and move…')!.click());
    vi.useFakeTimers();
    try {
    await act(async () => Array.from(document.querySelectorAll('button')).find(b => b.textContent === 'Stop and move')!.click());
    expect(gw.request.mock.calls.some(([m]) => m === 'session.resume')).toBe(false);
    await act(async () => vi.advanceTimersByTimeAsync(1000));
    expect(surface().textContent).toContain('Could not open this chat here: Owner still stopping');
    expect(gw.request.mock.calls.some(([m]) => m === 'session.resume')).toBe(false);
    await act(async () => Array.from(container.querySelectorAll('button')).find(b => b.textContent === 'Stop and move…')!.click());
    await act(async () => Array.from(document.querySelectorAll('button')).find(b => b.textContent === 'Stop and move')!.click());
    expect(gw.request).toHaveBeenCalledWith('session.move', { session_id: 'owned-chat', profile: 'a', owner_lease_id: 'owner-lease', confirm: true, stop_running: true });
    expect(gw.request).toHaveBeenCalledWith('session.resume', expect.objectContaining({ session_id: 'owned-chat', claim_ownership: true, auto_continue: false }));
    expect(gw.request.mock.calls.some(([m]) => m === 'prompt.submit')).toBe(false);
    expect(surface().textContent).toContain('This move cancelled 2 queued follow-up message(s)');
    } finally { vi.useRealTimers(); }
});

it('takes control on the same backend without restarting a request and restores its queued follow-up', async () => {
  sessionStorage.setItem('sci-web-chat:a', 'owned-chat');
  let owned = true;
  const respond = vi.fn();
  configureGateway = gw => {
    const base = gw.request.getMockImplementation()!;
    gw.request.mockImplementation(async (method, params) => {
      if (method === 'session.ownership') return { status: owned ? 'elsewhere' : 'available', session_id: 'owned-chat', lease_id: 'same-runtime', movable: true, transfer_kind: 'take_control', control_token: 'controller-generation' };
      if (method === 'session.move') {
        owned = false;
        // A question can arrive after attach but before the move RPC/resume snapshot returns.
        const approval: ServerRequest = { id: 'during-transfer', method: 'approval', params: { session_id: 'runtime-a', description: 'Keep this pending question', choices: ['once', 'deny'] }, respond, fail: vi.fn() };
        expect(Array.from(gw.requestHandlers).some(handler => handler(approval) === true)).toBe(true);
        return { status: 'transferred' };
      }
      const result = await base(method, params);
      if (method === 'session.resume') return { ...result, running: true, inflight: { assistant: 'Already streaming', streaming: true }, queued: { user: 'My follow-up' } };
      if (method === 'prompt.queue') return { items: [{ id: 'followup', text: 'My follow-up', editable: true }], revision: 1 };
      return result;
    });
  };
  await render(); const gw = instances[0];
  expect(document.querySelector('[role=dialog]')).toBeNull();
  expect(document.body.textContent).not.toContain('Stop and move');
  await act(async () => container.querySelector('details[aria-label="Chat access"] > summary')!.dispatchEvent(new MouseEvent('click', { bubbles: true })));
  await act(async () => Array.from(container.querySelectorAll('button')).find(b => b.textContent === 'Continue here')!.click());
  expect(gw.request).toHaveBeenCalledWith('session.move', expect.objectContaining({ owner_control_token: 'controller-generation', confirm: true, stop_running: false }));
  expect(surface().textContent).toContain('Already streaming');
  expect(surface().textContent).toContain('Queued messages (1)');
  expect(surface().querySelector<HTMLDetailsElement>('.chat-queue')?.open).toBe(false);
  expect(surface().textContent).toContain('Keep this pending question');
  expect(respond).not.toHaveBeenCalled();
  await act(async () => Array.from(container.querySelectorAll('button')).find(b => b.textContent === 'Allow once')!.click());
  expect(respond).toHaveBeenCalledWith({ choice: 'once' });
  await act(async () => gw.emit('message.delta', { text: ' continues' }));
  expect(surface().textContent).toContain('Already streaming continues');
  expect(gw.request.mock.calls.some(([m]) => ['prompt.submit', 'session.interrupt', 'session.close'].includes(m))).toBe(false);
});

it('waits for another backend without interrupting it or resending the request', async () => {
  sessionStorage.setItem('sci-web-chat:a', 'owned-chat');
  let owned = true;
  let waiting = true;
  configureGateway = gw => {
    const base = gw.request.getMockImplementation()!;
    gw.request.mockImplementation(async (method, params) => {
      if (method === 'session.ownership') return { status: owned ? 'elsewhere' : 'available', session_id: 'owned-chat', lease_id: 'owner-lease', movable: true, supports_wait: true };
      if (method === 'session.move') {
        if (waiting) return { status: 'pending' };
        owned = false; return { status: 'released' };
      }
      return base(method, params);
    });
  };
  await render(); const gw = instances[0];
  expect(document.querySelector('[role=dialog]')).toBeNull();
  await act(async () => container.querySelector('details[aria-label="Chat access"] > summary')!.dispatchEvent(new MouseEvent('click', { bubbles: true })));
  vi.useFakeTimers();
  try {
    await act(async () => Array.from(container.querySelectorAll('button')).find(b => b.textContent === 'Open when finished')!.click());
    expect(gw.request).toHaveBeenCalledWith('session.move', expect.objectContaining({ stop_running: false }));
    expect(surface().textContent).toContain('Nothing has been interrupted');
    expect(gw.request.mock.calls.some(([m]) => m === 'session.resume')).toBe(false);
    await act(async () => Array.from(container.querySelectorAll('button')).find(b => b.textContent === 'Cancel waiting')!.click());
    const moves = gw.request.mock.calls.filter(([m]) => m === 'session.move').length;
    await act(async () => vi.advanceTimersByTimeAsync(1000));
    expect(gw.request.mock.calls.filter(([m]) => m === 'session.move')).toHaveLength(moves);
    expect((surface().querySelector('.chat-composer textarea') as HTMLTextAreaElement).disabled).toBe(true);
    await act(async () => Array.from(container.querySelectorAll('button')).find(b => b.textContent === 'Open when finished')!.click());
    waiting = false;
    await act(async () => vi.advanceTimersByTimeAsync(1000));
    expect(gw.request).toHaveBeenCalledWith('session.resume', expect.objectContaining({ auto_continue: false }));
    expect(surface().textContent).not.toContain('This move cancelled');
    expect(gw.request.mock.calls.some(([m]) => ['prompt.submit', 'session.interrupt'].includes(m))).toBe(false);
  } finally { vi.useRealTimers(); }
});

it('shows the move confirmation after a server ownership refusal and ignores unattached output', async () => {
  sessionStorage.setItem('sci-web-chat:a', 'owned-chat');
  configureGateway = gw => {
    const base = gw.request.getMockImplementation()!;
    gw.request.mockImplementation(async (method, params) => {
      if (method === 'session.resume') throw new JsonRpcGatewayError('Chat is open elsewhere', { code: 4090,
        data: { ownership: { status: 'elsewhere', session_id: 'owned-chat', lease_id: 'other-owner', movable: true } } });
      return base(method, params);
    });
  };
  await render();
  expect(document.querySelector('[role=dialog]')).toBeNull();
  expect(document.body.textContent).toContain('Update that SCI instance after its work finishes');
  expect(Array.from(document.querySelectorAll('button')).some(button => button.textContent === 'Open when finished')).toBe(false);
  expect((surface().querySelector('.chat-composer textarea') as HTMLTextAreaElement).disabled).toBe(true);
  await act(async () => instances[0].emit('message.delta', { text: 'Foreign answer without its question' }));
  expect(surface().textContent).not.toContain('Foreign answer without its question');
  expect(instances[0].request.mock.calls.some(([method]) => method === 'session.move' || method === 'prompt.submit')).toBe(false);
});

it('makes a moved-away chat read-only without reconnecting or resending', async () => {
  await render(); const gw = instances[0];
  await fill('Keep my question'); await click('Send message');
  await act(async () => gw.emit('message.complete', { text: 'Saved answer', status: 'complete' }));
  await act(async () => gw.emit('session.reclaimed', { session_id: 'unrelated-chat', stored_session_id: 'other', reason: 'moved' }));
  expect(surface().textContent).not.toContain('Read-only in this window');
  await act(async () => gw.emit('session.reclaimed', { session_id: 'runtime-a', stored_session_id: 'stored-a', reason: 'moved' }));
  expect(surface().textContent).toContain('Read-only in this window');
  expect(container.querySelector<HTMLDetailsElement>('details[aria-label="Chat access"]')!.open).toBe(false);
  expect(surface().textContent).toContain('Saved answer');
  expect((surface().querySelector('.chat-composer textarea') as HTMLTextAreaElement).disabled).toBe(true);
  expect(sessionStorage.getItem('sci-web-chat:a')).toBe('');
  await render('a', false); await render('a', true);
  expect(instances).toHaveLength(1);
  expect(gw.request.mock.calls.filter(([m]) => m === 'prompt.submit')).toHaveLength(1);
});

it('isolates A→B→A and reconnects by resuming authoritative state without resending prompts', async () => {
  await render('a'); const first = instances[0];
  await fill('Only profile A'); await click('Send message');
  await act(async () => first.emit('message.complete', { text: 'Answer A', status: 'complete' }));
  await render('b'); const second = instances.at(-1)!;
  expect(first.closed).toBe(true);
  expect(surface().textContent).not.toContain('Only profile A');
  expect(second.request).toHaveBeenCalledWith('session.create', expect.objectContaining({ profile: 'b' }));
  await act(async () => first.emit('message.delta', { text: 'stale event' }));
  expect(surface().textContent).not.toContain('stale event');
  await render('a'); const third = instances.at(-1)!;
  expect(third.request).toHaveBeenCalledWith('session.resume', expect.objectContaining({ profile: 'a', session_id: 'stored-a' }));
  await act(async () => third.stateHandlers.forEach(h => h('closed')));
  expect(surface().textContent).toContain('Work may still be running');
  expect((surface().querySelector('.chat-composer textarea') as HTMLTextAreaElement).disabled).toBe(true);
  await act(async () => (Array.from(container.querySelectorAll('button')).find(b => b.textContent === 'Reconnect')!).click());
  expect(third.request.mock.calls.filter(([method]) => method === 'prompt.submit')).toHaveLength(0);
  expect(third.request.mock.calls.filter(([method]) => method === 'session.resume')).toHaveLength(2);
});

it.each([
  { side: false, persist: false, deferred: false, effort: 'low' },
  { side: false, persist: true, deferred: false, effort: 'medium' },
  { side: true, persist: false, deferred: true, effort: 'high' },
])('switches the actual conversation and follows backend identity ($side/$persist/$deferred)', async ({ side, persist, deferred, effort }) => {
  await render();
  if (side) { await fill('/side'); await click('Send message'); }
  const gw = instances.at(-1)!;
  const original = gw.request.getMockImplementation()!;
  gw.request.mockImplementation(async (method, params) => {
    if (method === 'config.set') return { key: 'model', value: 'discoveryrsi', confirm_required: false, deferred };
    return original(method, params);
  });
  await click('Choose model. Current model: model-a');
  expect(gw.request).toHaveBeenCalledWith('model.options', expect.objectContaining({ session_id: side ? 'side-a' : 'runtime-a', profile: 'a' }));
  const dialog = document.querySelector('[role=dialog]')!;
  expect(dialog.textContent).toContain('current: model-a');
  await act(async () => (Array.from(dialog.querySelectorAll('button')).find(b => b.textContent?.trim() === 'discoveryrsi')!).click());
  await act(async () => {
    const select = dialog.querySelector('[aria-label="Reasoning effort"]') as HTMLSelectElement;
    select.value = effort; select.dispatchEvent(new Event('change', { bubbles: true }));
  });
  if (persist) await act(async () => (dialog.querySelector('#model-picker-persist-global') as HTMLElement).click());
  await act(async () => (Array.from(dialog.querySelectorAll('button')).find(b => b.textContent?.trim() === 'Switch')!).click());
  expect(gw.request).toHaveBeenCalledWith('config.set', expect.objectContaining({
    session_id: side ? 'side-a' : 'runtime-a', profile: 'a', key: 'model',
    value: `discoveryrsi --provider boltzmann_models${persist ? ' --global' : ''} --reasoning ${effort}`,
  }));
  expect(surface().querySelector('.chat-model-picker')?.textContent).toContain(deferred ? 'model-a' : 'discoveryrsi');
  await act(async () => gw.emit('session.info', { model: 'glm', provider: 'boltzmann_models' }));
  expect(surface().querySelector('.chat-model-picker')?.textContent).toContain('glm');
  if (side) {
    await click('Close side conversation');
    expect(surface().querySelector('.chat-model-picker')?.textContent).toContain('model-a');
    expect(instances[0].request.mock.calls.some(([method]) => method === 'config.set')).toBe(false);
  }
});

it.each([false, true])('offers /plan and sends its backend planning instructions in the owning chat (side=%s)', async side => {
  await render();
  if (side) { await fill('/side'); await click('Send message'); }
  const gw = instances.at(-1)!;
  const original = gw.request.getMockImplementation()!;
  const planningPrompt = '[/plan — plan mode]\nPrepare a plan for the requested task; do not implement it.';
  gw.request.mockImplementation(async (method, params) => {
    if (method === 'slash.exec') return { type: 'send', message: planningPrompt };
    return original(method, params);
  });
  await fill('/pl');
  const option = surface().querySelector('[role=option]') as HTMLButtonElement;
  expect(option?.textContent).toContain('/plan');
  await act(async () => option.click());
  expect((surface().querySelector('.chat-composer textarea') as HTMLTextAreaElement).value).toBe('/plan ');
  await fill('/plan Improve onboarding');
  await click('Send message');
  expect(gw.request).toHaveBeenCalledWith('slash.exec', {
    profile: 'a', session_id: side ? 'side-a' : 'runtime-a', command: '/plan Improve onboarding',
  });
  expect(gw.request.mock.calls.filter(([method]) => method === 'prompt.submit')).toEqual([
    ['prompt.submit', { profile: 'a', session_id: side ? 'side-a' : 'runtime-a', surface: 'web', text: planningPrompt }],
  ]);
  expect(surface().querySelector('[role=log]')?.textContent).not.toContain(planningPrompt);
});

it.each([true, false])('suggests /explain_video and submits only a confirmed review (confirmed=%s)', async confirmed => {
  await render();
  const gw = instances[0];
  const original = gw.request.getMockImplementation()!;
  const seed = 'Create a video from the reviewed evidence.json.';
  gw.request.mockImplementation(async (method, params) => {
    if (method === 'plugin.boltzmann.video.review') {
      return { seed: confirmed ? seed : null, message: 'Video generation cancelled.' };
    }
    return original(method, params);
  });
  await fill('/explain');
  const option = surface().querySelector('[role=option]') as HTMLButtonElement;
  expect(option?.textContent).toContain('/explain_video');
  await act(async () => option.click());
  expect((surface().querySelector('.chat-composer textarea') as HTMLTextAreaElement).value).toBe('/explain_video ');
  await fill('/explain_video Focus on the result');
  await click('Send message');
  expect(gw.request).toHaveBeenCalledWith('plugin.boltzmann.video.review', {
    profile: 'a', session_id: 'runtime-a', direction: 'Focus on the result',
  }, 720_000);
  expect(gw.request.mock.calls.filter(([method]) => method === 'prompt.submit')).toEqual(confirmed ? [
    ['prompt.submit', { profile: 'a', session_id: 'runtime-a', surface: 'web', text: seed }],
  ] : []);
});

it.each(['idle', 'queue', 'steer'])('opens an independent side chat while main is %s and keeps main running', async mode => {
  await render();
  const main = instances[0];
  if (mode !== 'idle') {
    await fill('Keep working'); await click('Send message');
    await act(async () => main.emit('message.delta', { text: 'Main progress' }));
    if (mode === 'steer') await act(async () => Array.from(container.querySelectorAll('button')).find(b => b.textContent === 'Steer')!.click());
  }
  await fill('/side'); await click(mode === 'idle' ? 'Send message' : mode === 'queue' ? 'Queue message' : 'Steer response');
  const side = instances.at(-1)!;
  expect(side).not.toBe(main);
  expect(main.closed).toBe(false);
  expect(side.request).toHaveBeenCalledWith('session.branch_stored', {
    profile: 'a', source: 'web', close_on_disconnect: false, side_conversation: true,
    parent_session_id: 'runtime-a',
  });
  expect(main.request.mock.calls.some(([method]) => ['slash.exec', 'session.steer', 'session.interrupt'].includes(method))).toBe(false);
  expect(main.request.mock.calls.filter(([method]) => method === 'prompt.submit')).toHaveLength(mode === 'idle' ? 0 : 1);
  expect(surface().querySelector('.chat-model-picker')?.textContent).toContain('model-a');
  await click('Choose model. Current model: model-a');
  expect(side.request).toHaveBeenCalledWith('model.options', expect.objectContaining({ session_id: 'side-a' }));
  const dialog = document.querySelector('[role=dialog]')!;
  expect(dialog.querySelector('#model-picker-persist-global')).toBeNull();
  await act(async () => Array.from(dialog.querySelectorAll('button')).find(b => b.textContent === 'Cancel')!.click());
  await fill('Side question'); await click('Send message');
  expect(side.request).toHaveBeenCalledWith('prompt.submit', expect.objectContaining({ session_id: 'side-a', text: 'Side question' }));
  await act(async () => {
    side.emit('message.complete', { text: 'Side answer', status: 'complete' });
    if (mode !== 'idle') main.emit('message.delta', { text: ' continues' });
  });
  expect(surface().textContent).toContain('Side answer');
  expect(surface().textContent).not.toContain('Main progress');
  await click('Close side conversation');
  expect(surface().textContent).not.toContain('Side answer');
  if (mode !== 'idle') {
    expect(surface().textContent).toContain('Main progress continues');
    expect(surface().querySelector('[aria-label="Stop response"]')).not.toBeNull();
  }
  expect(main.closed).toBe(false);
});

it.each(['a', 'b'])('focuses and switches main ↔ side without losing drafts, replies or connections in profile %s', async profile => {
  await render(profile);
  const main = instances[0];
  const mainField = surface().querySelector('textarea')!;
  expect(document.activeElement).toBe(mainField);
  await fill('Main task'); await click('Send message');
  await fill('/side'); await click('Queue message');
  const side = instances[1];
  const sideField = surface().querySelector('textarea')!;
  expect(document.activeElement).toBe(sideField);
  await fill('Side question'); await click('Send message');
  await fill('Keep my side draft');
  await click('Switch to main conversation');
  expect(surface().querySelector('textarea')).toBe(mainField);
  expect(document.activeElement).toBe(mainField);
  await fill('Keep my main draft');
  await act(async () => {
    side.emit('message.complete', { text: 'Background side answer', status: 'complete' }, profile);
    side.emit('session.info', { model: 'glm', provider: 'boltzmann_models' }, profile);
    main.emit('message.delta', { text: 'Main is still running' }, profile);
  });
  expect(document.activeElement).toBe(mainField);
  expect(surface().textContent).not.toContain('Background side answer');
  await click('Switch to side conversation');
  expect(document.activeElement).toBe(sideField);
  expect(sideField.value).toBe('Keep my side draft');
  expect(surface().textContent).toContain('Background side answer');
  expect(surface().querySelector('.chat-model-picker')?.textContent).toContain('glm');
  await act(async () => { window.dispatchEvent(new KeyboardEvent('keydown', { key: '/', code: 'Slash', ctrlKey: true, bubbles: true, cancelable: true })); });
  expect(document.activeElement).toBe(mainField);
  expect(mainField.value).toBe('Keep my main draft');
  expect(surface().querySelector('.chat-model-picker')?.textContent).toContain(`model-${profile}`);
  expect(surface().textContent).toContain('Main is still running');
  await act(async () => { window.dispatchEvent(new KeyboardEvent('keydown', { key: '/', code: 'Slash', ctrlKey: true, bubbles: true, cancelable: true })); });
  expect(document.activeElement).toBe(sideField);
  expect(instances).toHaveLength(2);
  for (const gw of [main, side]) {
    expect(gw.closed).toBe(false);
    expect(gw.request.mock.calls.filter(([method]) => method === 'prompt.submit')).toHaveLength(1);
    expect(gw.request.mock.calls.some(([method]) => ['session.resume', 'session.interrupt', 'session.close'].includes(method))).toBe(false);
  }
  // /side selects the existing discussion; only Close discards its live UI.
  await click('Switch to main conversation');
  await fill('/side'); await click('Queue message');
  expect(instances).toHaveLength(2);
  expect(surface().querySelector('textarea')).toBe(sideField);
  expect(sideField.value).toBe('Keep my side draft');
  await click('Close side conversation');
  expect(document.activeElement).toBe(mainField);
  expect(side.closed).toBe(true);
  expect(main.closed).toBe(false);
  expect(container.querySelector('[aria-label="Switch to side conversation"]')).toBeNull();
});

it('omits the chat top bar everywhere and exposes Permissions inside the chatbox', async () => {
  await render();
  expect(container.querySelector('.boltz-stage-topbar')).toBeNull();
  expect(container.querySelector('[aria-label="New chat"]')).toBeNull();
  const permBtn = container.querySelector('.chat-composer [aria-label="Permissions"]') as HTMLButtonElement | null;
  expect(permBtn).not.toBeNull();
  await act(async () => permBtn!.click());
  expect(container.querySelector('.chat-composer [role="dialog"][aria-label="Permissions and model controls"]')).not.toBeNull();
});
