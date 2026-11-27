// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest';
import { setManagementProfile } from './api';
import { MAX_RECORDING_BYTES, synthesizeChatSpeech, transcribeChatAudio } from './chat-audio';

afterEach(() => { setManagementProfile(''); delete window.__HERMES_SESSION_TOKEN__; vi.unstubAllGlobals(); });

it('routes both audio operations through explicit A → B → A profiles and dashboard authentication', async () => {
  setManagementProfile('unrelated-management-profile'); window.__HERMES_SESSION_TOKEN__ = 'dashboard-auth';
  const fetchAudio = vi.fn(async (url: string) => new Response(JSON.stringify(url.includes('/transcribe')
    ? { ok: true, transcript: 'Reviewed words' } : { ok: true, data_url: 'data:audio/wav;base64,AAAA' })));
  vi.stubGlobal('fetch', fetchAudio);
  for (const profile of ['a', 'b', 'a']) {
    const signal = new AbortController().signal;
    expect(await transcribeChatAudio(new Blob(['speech'], { type: 'audio/mp4' }), profile, signal)).toBe('Reviewed words');
    expect(await synthesizeChatSpeech('Visible response', profile, signal)).toBe('data:audio/wav;base64,AAAA');
  }
  const requests = fetchAudio.mock.calls as unknown as Array<[string, RequestInit]>;
  expect(requests.map(([url]) => new URL(url, 'http://localhost').searchParams.get('profile'))).toEqual(['a', 'a', 'b', 'b', 'a', 'a']);
  for (const [, options] of requests) {
    expect((options.headers as Headers).get('X-Hermes-Session-Token')).toBe('dashboard-auth');
    expect(options.method).toBe('POST'); expect(options.credentials).toBe('include');
    expect(options.body).not.toContain('apiToken');
  }
});

it('rejects empty, oversized and cancelled recordings, and never retries failed synthesis with another provider', async () => {
  const fetchAudio = vi.fn(async () => new Response(JSON.stringify({ detail: 'Speech provider authorization failed' }), { status: 403 }));
  vi.stubGlobal('fetch', fetchAudio);
  const controller = new AbortController();
  await expect(transcribeChatAudio(new Blob(), 'a', controller.signal)).rejects.toThrow('No audio');
  await expect(transcribeChatAudio(new Blob([new Uint8Array(MAX_RECORDING_BYTES + 1)]), 'a', controller.signal)).rejects.toThrow('25 MB');
  controller.abort();
  await expect(transcribeChatAudio(new Blob(['speech']), 'a', controller.signal)).rejects.toThrow();
  expect(fetchAudio).not.toHaveBeenCalled();
  await expect(synthesizeChatSpeech('Response', 'a', new AbortController().signal)).rejects.toThrow();
  expect(fetchAudio).toHaveBeenCalledOnce();
});
