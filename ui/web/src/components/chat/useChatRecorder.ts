import { useCallback, useEffect, useRef, useState } from 'react';
import { MAX_RECORDING_BYTES, transcribeChatAudio } from '@/lib/chat-audio';

type RecordingStatus = 'idle' | 'requesting' | 'recording' | 'transcribing';
interface RecorderOptions { profile: string; enabled: boolean; onTranscript: (text: string) => void }

function microphoneError(cause: unknown): string {
  if (cause instanceof DOMException) {
    if (['NotAllowedError', 'SecurityError'].includes(cause.name)) return 'Microphone permission was denied. Allow it in your browser’s site settings.';
    if (cause.name === 'NotFoundError') return 'No microphone was found. Connect one and try again.';
    if (cause.name === 'NotReadableError') return 'The microphone is unavailable or in use by another application.';
  }
  return cause instanceof Error ? cause.message : String(cause);
}

export function useChatRecorder({ profile, enabled, onTranscript }: RecorderOptions) {
  const [status, setStatus] = useState<RecordingStatus>('idle');
  const [error, setError] = useState('');
  const [elapsed, setElapsed] = useState(0);
  const generation = useRef(0);
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const request = useRef<AbortController | null>(null);
  const clock = useRef<ReturnType<typeof setInterval> | null>(null);
  const meter = useRef<AudioContext | null>(null);
  const callback = useRef(onTranscript);
  const allowed = useRef(false);
  useEffect(() => { callback.current = onTranscript; }, [onTranscript]);
  const releaseCapture = useCallback(() => {
    if (clock.current !== null) clearInterval(clock.current);
    clock.current = null;
    const audioContext = meter.current; meter.current = null;
    if (audioContext && audioContext.state !== 'closed') void audioContext.close().catch(() => {});
    const current = recorder.current; recorder.current = null;
    if (current) { current.onstop = null; current.ondataavailable = null; current.onerror = null; if (current.state !== 'inactive') current.stop(); }
    stream.current?.getTracks().forEach(track => { track.onended = null; track.stop(); }); stream.current = null;
  }, []);
  const release = useCallback(() => {
    generation.current++; request.current?.abort(); request.current = null; releaseCapture();
  }, [releaseCapture]);
  const cancel = useCallback(() => { release(); setStatus('idle'); setElapsed(0); }, [release]);
  useEffect(() => {
    cancel(); setError('');
    allowed.current = enabled;
    return () => { allowed.current = false; release(); };
  }, [enabled, profile, cancel, release]);
  const finish = useCallback(() => {
    if (recorder.current?.state === 'recording') { setStatus('transcribing'); recorder.current.stop(); }
  }, []);
  const start = useCallback(async (continuous = false) => {
    if (!allowed.current || recorder.current || request.current) return false;
    release(); const token = generation.current; setError(''); setElapsed(0);
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError('Microphone recording requires HTTPS or localhost and a supported browser.'); return false;
    }
    setStatus('requesting');
    try {
      const capture = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true }, video: false });
      if (token !== generation.current || !allowed.current) { capture.getTracks().forEach(track => track.stop()); return false; }
      stream.current = capture;
      const mimeType = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/webm', 'audio/ogg;codecs=opus'].find(type => MediaRecorder.isTypeSupported(type));
      const recording = new MediaRecorder(capture, mimeType ? { mimeType } : undefined); recorder.current = recording;
      const chunks: Blob[] = []; let size = 0;
      recording.ondataavailable = event => {
        if (token !== generation.current) return;
        size += event.data.size;
        if (size > MAX_RECORDING_BYTES) { cancel(); setError('Recording exceeds 25 MB. Record a shorter message.'); }
        else if (event.data.size) chunks.push(event.data);
      };
      recording.onerror = () => { cancel(); setError('Microphone recording failed. Try again.'); };
      capture.getTracks().forEach(track => { track.onended = () => { cancel(); setError('The microphone disconnected.'); }; });
      recording.onstop = async () => {
        if (token !== generation.current || !allowed.current) return;
        const audio = new Blob(chunks, { type: recording.mimeType || chunks[0]?.type || 'audio/webm' });
        releaseCapture(); setStatus('transcribing');
        const controller = new AbortController(); request.current = controller;
        try {
          const text = await transcribeChatAudio(audio, profile, controller.signal);
          if (token !== generation.current || !allowed.current) return;
          if (text) callback.current(text);
          else setError('No speech was detected. Try recording again.');
        } catch (cause) {
          if (token === generation.current && !controller.signal.aborted) {
            const reason = microphoneError(cause);
            setError(reason.includes('No STT provider available')
              ? 'Speech-to-text is not configured. For free local transcription, run “sci pm install --extra stt-whisper”, then restart the dashboard. Or configure a speech provider in settings.'
              : `Transcription unavailable: ${reason.replace(/[.\s]+$/, '')}. Check this profile’s speech-to-text settings.`);
          }
        } finally {
          if (token === generation.current) { request.current = null; setStatus('idle'); }
        }
      };
      // Silence detection is optional; Stop recording remains usable without Web Audio.
      let analyser: AnalyserNode | undefined;
      if (continuous && typeof AudioContext !== 'undefined') {
        try {
          const context = new AudioContext(); meter.current = context;
          analyser = context.createAnalyser(); analyser.fftSize = 2048;
          context.createMediaStreamSource(capture).connect(analyser);
          await context.resume();
        } catch { if (meter.current) void meter.current.close().catch(() => {}); meter.current = null; analyser = undefined; }
      }
      if (token !== generation.current || !allowed.current) return false;
      recording.start(250); setStatus('recording');
      const started = Date.now(); let lastSpeech = started; let heard = false;
      const samples = new Float32Array(analyser?.fftSize || 0);
      clock.current = setInterval(() => {
        const now = Date.now(); setElapsed(Math.floor((now - started) / 1000));
        if (analyser && meter.current?.state === 'running') {
          analyser.getFloatTimeDomainData(samples);
          const rms = Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length);
          if (rms > 0.015) { heard = true; lastSpeech = now; }
          if (heard && now - lastSpeech > 1500) finish();
          else if (!heard && now - started > 15_000) { cancel(); setError('No speech detected. Start voice again when you are ready.'); }
        }
        if (now - started >= 120_000) finish();
      }, 250);
      return true;
    } catch (cause) {
      if (token === generation.current) { releaseCapture(); setStatus('idle'); setError(microphoneError(cause)); }
      return false;
    }
  }, [cancel, finish, profile, release, releaseCapture]);
  return { status, error, elapsed, start, finish, cancel };
}
