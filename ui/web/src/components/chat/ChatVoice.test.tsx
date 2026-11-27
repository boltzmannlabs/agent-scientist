// @vitest-environment jsdom
import { act } from 'react';
import { MemoryRouter } from 'react-router';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { ChatComposer } from './ChatComposer';
import { useChatSpeech } from './useChatSpeech';
import { emptyChat, type WebChatState } from '@/lib/web-chat-state';

class Recording {
  static instances: Recording[] = [];
  static isTypeSupported(type: string) { return type === 'audio/webm;codecs=opus'; }
  state = 'inactive'; mimeType = 'audio/webm;codecs=opus';
  ondataavailable: ((event: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  onerror: (() => void) | null = null;
  constructor() { Recording.instances.push(this); }
  start() { this.state = 'recording'; }
  stop() {
    this.state = 'inactive';
    queueMicrotask(() => {
      this.ondataavailable?.({ data: new Blob(['recorded speech'], { type: this.mimeType }) });
      this.onstop?.();
    });
  }
}
class Playback {
  static instances: Playback[] = [];
  onended: (() => void) | null = null;
  onerror: (() => void) | null = null;
  play = vi.fn(async () => {});
  pause = vi.fn(); removeAttribute = vi.fn(); load = vi.fn();
  src: string;
  constructor(src: string) { this.src = src; Playback.instances.push(this); }
}
const send = vi.fn(async () => true);
let root: Root; let host: HTMLDivElement;
let getUserMedia: ReturnType<typeof vi.fn>;
let fetchAudio: ReturnType<typeof vi.fn>;
let stopTrack: ReturnType<typeof vi.fn>;
let profile = 'a'; let active = true; let state: WebChatState;
function Harness() {
  const speech = useChatSpeech(profile, active);
  return <><ChatComposer active={active} disabled={!active} busy={state.busy} prefill="" onSend={send} onStop={vi.fn()}
    onQueue={send} onSteer={send} modelLabel="qwen" contextPercent={null} contextEstimated={false} onCompact={vi.fn()} commands={[]}
    voice={{ profile, speech, state }} />
    <button onClick={() => void speech.speak('**Visible answer**\n```python\nsecret_code()\n```', 'answer')}>Read test answer</button>
    {speech.error && <p role="alert">{speech.error}</p>}</>;
}
async function render() { await act(async () => root.render(<MemoryRouter><Harness /></MemoryRouter>)); }
async function click(label: string) {
  await act(async () => host.querySelector<HTMLButtonElement>(`[aria-label="${label}"]`)!.click());
}
const draft = () => host.querySelector('textarea')!.value;
async function type(text: string) {
  await act(async () => {
    const input = host.querySelector('textarea')!;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!.call(input, text);
    input.dispatchEvent(new Event('input', { bubbles: true }));
  });
}
async function finishRecording() {
  const count = fetchAudio.mock.calls.length;
  await act(async () => {
    Recording.instances.at(-1)!.stop();
    await vi.waitFor(() => expect(fetchAudio.mock.calls.length).toBeGreaterThan(count), { timeout: 3000 });
  });
}
beforeEach(() => {
  vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true);
  vi.stubGlobal('isSecureContext', true);
  vi.stubGlobal('MediaRecorder', Recording); vi.stubGlobal('Audio', Playback);
  Recording.instances = []; Playback.instances = [];
  stopTrack = vi.fn();
  getUserMedia = vi.fn(async () => ({ getTracks: () => [{ stop: stopTrack, onended: null }] }));
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia } });
  fetchAudio = vi.fn(async (url: string) => new Response(JSON.stringify(url.includes('/transcribe')
    ? { ok: true, transcript: 'Explain enzyme solubility' }
    : { ok: true, data_url: 'data:audio/mpeg;base64,AAAA' }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
  vi.stubGlobal('fetch', fetchAudio);
  send.mockClear(); profile = 'a'; active = true; state = { ...emptyChat, messages: [] };
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.unstubAllGlobals(); });

it('dictates through the authenticated profile API into the existing draft without submitting', async () => {
  window.__HERMES_SESSION_TOKEN__ = 'test-dashboard-token';
  await render(); await type('Please'); await click('Dictate message');
  expect(getUserMedia).toHaveBeenCalledWith({ audio: { echoCancellation: true, noiseSuppression: true }, video: false });
  await finishRecording();
  expect(draft()).toBe('Please Explain enzyme solubility');
  expect(send).not.toHaveBeenCalled(); expect(stopTrack).toHaveBeenCalled();
  const [url, options] = fetchAudio.mock.calls[0];
  expect(url).toBe('/api/audio/transcribe?profile=a');
  expect(options.headers.get('X-Hermes-Session-Token')).toBe('test-dashboard-token');
  expect(JSON.parse(options.body).mime_type).toBe('audio/webm;codecs=opus');
  delete window.__HERMES_SESSION_TOKEN__;
});

it('releases a late microphone grant and ignores late transcription across A → B → A', async () => {
  let grant!: (stream: unknown) => void;
  getUserMedia.mockImplementationOnce(() => new Promise(resolve => { grant = resolve; }));
  await render(); await click('Dictate message');
  profile = 'b'; await render();
  await act(async () => grant({ getTracks: () => [{ stop: stopTrack }] }));
  expect(stopTrack).toHaveBeenCalledOnce(); expect(fetchAudio).not.toHaveBeenCalled();
  let answer!: (response: Response) => void;
  fetchAudio.mockImplementationOnce(() => new Promise(resolve => { answer = resolve; }));
  await click('Dictate message'); await finishRecording();
  expect(fetchAudio.mock.calls[0][0]).toBe('/api/audio/transcribe?profile=b');
  profile = 'a'; await render();
  expect(fetchAudio.mock.calls[0][1].signal.aborted).toBe(true);
  await act(async () => answer(new Response(JSON.stringify({ ok: true, transcript: 'Wrong profile' }))));
  expect(draft()).toBe(''); expect(send).not.toHaveBeenCalled();
});

it('reports permission denial and insecure origins without sending audio or messages', async () => {
  getUserMedia.mockRejectedValueOnce(new DOMException('denied', 'NotAllowedError'));
  await render(); await click('Dictate message');
  expect(host.textContent).toContain('Microphone permission was denied');
  vi.stubGlobal('isSecureContext', false); await click('Dictate message');
  expect(host.textContent).toContain('HTTPS or localhost');
  expect(fetchAudio).not.toHaveBeenCalled(); expect(send).not.toHaveBeenCalled();
});

it('shows actionable local-STT setup guidance instead of the provider diagnostic list', async () => {
  fetchAudio.mockResolvedValueOnce(new Response(JSON.stringify({ detail: 'No STT provider available. Install faster-whisper, set GROQ_API_KEY or OPENAI_API_KEY.' }), { status: 400 }));
  await render(); await click('Dictate message'); await finishRecording();
  expect(host.textContent).toContain('sci pm install --extra stt-whisper');
  expect(host.textContent).toContain('restart the dashboard');
  expect(host.textContent).not.toContain('GROQ_API_KEY');
  expect(host.querySelector('a')?.getAttribute('href')).toBe('/config?profile=a');
  expect(send).not.toHaveBeenCalled();
});

it('speaks visible text once and releases playback when the conversation becomes inactive', async () => {
  await render();
  await act(async () => Array.from(host.querySelectorAll('button')).find(button => button.textContent === 'Read test answer')!.click());
  expect(JSON.parse(fetchAudio.mock.calls[0][1].body).text).toBe('Visible answer');
  expect(fetchAudio.mock.calls[0][0]).toBe('/api/audio/speak?profile=a');
  expect(Playback.instances[0].play).toHaveBeenCalledOnce();
  active = false; await render();
  expect(Playback.instances[0].pause).toHaveBeenCalledOnce();
  expect(send).not.toHaveBeenCalled();
});

it('distinguishes a rejected speech provider from browser sound permission without retrying', async () => {
  fetchAudio.mockResolvedValueOnce(new Response(JSON.stringify({ detail: 'TTS generation failed (edge): 403, Invalid response status, url=wss://speech.example/?token=opaque' }), { status: 400 }));
  await render();
  const speakButton = () => Array.from(host.querySelectorAll('button')).find(button => button.textContent === 'Read test answer')!;
  await act(async () => speakButton().click());
  expect(host.textContent).toContain('Edge speech service rejected');
  expect(host.textContent).toContain('sci pm install --extra piper');
  expect(host.textContent).not.toContain('token=opaque');
  expect(fetchAudio).toHaveBeenCalledOnce(); expect(Playback.instances).toHaveLength(0);
  const createAudio = class extends Playback {
    constructor(src: string) { super(src); this.play.mockRejectedValueOnce(new DOMException('blocked', 'NotAllowedError')); }
  };
  vi.stubGlobal('Audio', createAudio);
  await act(async () => speakButton().click());
  expect(host.textContent).toContain('browser blocked sound playback');
  expect(host.textContent).not.toContain('Edge speech service rejected');
  expect(fetchAudio).toHaveBeenCalledTimes(2);
});

it('runs a voice turn, speaks only its new reply, then listens again; ending voice leaves the agent alone', async () => {
  state = { ...emptyChat, messages: [{ id: 'old', role: 'assistant', text: 'Saved history' }] };
  await render();
  expect(fetchAudio).not.toHaveBeenCalled();
  await click('Start voice conversation'); await finishRecording();
  expect(send).toHaveBeenCalledExactlyOnceWith('Explain enzyme solubility', []);
  state = { ...state, busy: true }; await render();
  state = { ...state, busy: false, messages: [...state.messages, { id: 'new', role: 'assistant', text: 'New spoken reply' }] }; await render();
  expect(JSON.parse(fetchAudio.mock.calls.at(-1)![1].body).text).toBe('New spoken reply');
  await act(async () => Playback.instances.at(-1)!.onended?.());
  expect(getUserMedia).toHaveBeenCalledTimes(2);
  await click('End voice conversation');
  expect(Recording.instances.at(-1)!.state).toBe('inactive');
  expect(send).toHaveBeenCalledTimes(1);
  expect(fetchAudio.mock.calls.every(([url]) => url.includes('/api/audio/'))).toBe(true);
});

it('auto-read does not replay saved history and a stopped response does not restart the microphone', async () => {
  state = { ...emptyChat, messages: [{ id: 'old', role: 'assistant', text: 'Saved history' }] };
  await render(); await click('Read new replies aloud');
  expect(fetchAudio).not.toHaveBeenCalled();
  state = { ...state, messages: [...state.messages, { id: 'new', role: 'assistant', text: 'Fresh response' }] }; await render();
  expect(JSON.parse(fetchAudio.mock.calls[0][1].body).text).toBe('Fresh response');
  await act(async () => Playback.instances[0].onended?.());
  await click('Start voice conversation'); await finishRecording();
  state = { ...state, busy: false, status: 'Stopped' }; await render();
  expect(host.textContent).toContain('response stopped or failed');
  expect(getUserMedia).toHaveBeenCalledTimes(1);
});

it('never plays late synthesis after ending voice or changing profile', async () => {
  let answer!: (response: Response) => void;
  fetchAudio.mockImplementationOnce(() => new Promise(resolve => { answer = resolve; }));
  await render();
  await act(async () => Array.from(host.querySelectorAll('button')).find(button => button.textContent === 'Read test answer')!.click());
  profile = 'b'; await render();
  expect(fetchAudio.mock.calls[0][1].signal.aborted).toBe(true);
  await act(async () => answer(new Response(JSON.stringify({ ok: true, data_url: 'data:audio/mpeg;base64,AAAA' }))));
  expect(Playback.instances).toHaveLength(0); expect(send).not.toHaveBeenCalled();
});

it('ends a voice recording after speech followed by silence without sending duplicate messages', async () => {
  let amplitude = 0.05;
  class Meter {
    state = 'running';
    createAnalyser() { return { fftSize: 2048, getFloatTimeDomainData: (data: Float32Array) => data.fill(amplitude) }; }
    createMediaStreamSource() { return { connect: vi.fn() }; }
    resume = vi.fn(async () => {});
    close = vi.fn(async () => { this.state = 'closed'; });
  }
  vi.stubGlobal('AudioContext', Meter); vi.useFakeTimers();
  try {
    await render(); await click('Start voice conversation');
    await act(async () => vi.advanceTimersByTimeAsync(250));
    amplitude = 0;
    await act(async () => vi.advanceTimersByTimeAsync(2000));
    await act(async () => vi.waitFor(() => expect(send).toHaveBeenCalledOnce(), { timeout: 3000 }));
    expect(Recording.instances[0].state).toBe('inactive');
    expect(fetchAudio).toHaveBeenCalledOnce(); expect(stopTrack).toHaveBeenCalled();
    await click('End voice conversation');
  } finally { vi.useRealTimers(); }
});
