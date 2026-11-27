import { fetchJSON } from './api';

export const MAX_RECORDING_BYTES = 25 * 1024 * 1024;

async function audioRequest<T>(path: string, profile: string, body: object, signal: AbortSignal): Promise<T> {
  return fetchJSON<T>(`${path}?profile=${encodeURIComponent(profile)}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    signal: AbortSignal.any([signal, AbortSignal.timeout(120_000)]),
  });
}

export async function transcribeChatAudio(blob: Blob, profile: string, signal: AbortSignal): Promise<string> {
  if (!blob.size) throw new Error('No audio was recorded. Try speaking again.');
  if (blob.size > MAX_RECORDING_BYTES) throw new Error('Recording exceeds 25 MB. Record a shorter message.');
  const data = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error('Could not read the recording.'));
    reader.readAsDataURL(blob);
  });
  signal.throwIfAborted();
  const result = await audioRequest<{ ok: boolean; transcript?: string }>('/api/audio/transcribe', profile,
    { data_url: data, mime_type: blob.type || 'audio/webm' }, signal);
  if (!result.ok || typeof result.transcript !== 'string') throw new Error('Transcription failed. Check this profile’s speech-to-text setup.');
  return result.transcript.trim();
}

export async function synthesizeChatSpeech(text: string, profile: string, signal: AbortSignal): Promise<string> {
  const result = await audioRequest<{ ok: boolean; data_url?: string }>('/api/audio/speak', profile, { text }, signal);
  if (!result.ok || !result.data_url?.startsWith('data:audio/')) {
    throw new Error('Speech synthesis failed. Check this profile’s text-to-speech setup.');
  }
  return result.data_url;
}

export function textForSpeech(text: string): string {
  return text.replace(/```[\s\S]*?(?:```|$)/g, '')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/https?:\/\/\S+|MEDIA:\S+/g, '')
    .replace(/^\s*(?:#{1,6}|>)\s+/gm, '').replace(/[*`~]/g, '').trim();
}
