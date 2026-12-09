import { useCallback, useEffect, useRef, useState } from 'react';
import { synthesizeChatSpeech, textForSpeech } from '@/lib/chat-audio';

export interface ChatSpeech {
  enabled: boolean;
  status: 'idle' | 'preparing' | 'speaking';
  messageId: string;
  error: string;
  errorMessageId: string;
  speak: (text: string, messageId?: string) => Promise<boolean>;
  stop: () => void;
}

export function useChatSpeech(profile: string, enabled: boolean): ChatSpeech {
  const [status, setStatus] = useState<ChatSpeech['status']>('idle');
  const [messageId, setMessageId] = useState('');
  const [error, setError] = useState('');
  const [errorMessageId, setErrorMessageId] = useState('');
  const request = useRef<AbortController | null>(null);
  const player = useRef<HTMLAudioElement | null>(null);
  const settle = useRef<((ok: boolean) => void) | null>(null);
  const allowed = useRef(false);
  const release = useCallback(() => {
    request.current?.abort(); request.current = null;
    if (player.current) {
      player.current.onended = null; player.current.onerror = null;
      player.current.pause(); player.current.removeAttribute('src'); player.current.load(); player.current = null;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      try { window.speechSynthesis.cancel(); } catch { /* ignore */ }
    }
    settle.current?.(false); settle.current = null;
  }, []);
  const stop = useCallback(() => { release(); setStatus('idle'); setMessageId(''); setError(''); setErrorMessageId(''); }, [release]);
  useEffect(() => {
    stop();
    allowed.current = enabled;
    return () => { allowed.current = false; release(); };
  }, [enabled, profile, release, stop]);

  const speak = useCallback(async (text: string, id = '') => {
    if (!allowed.current) return false;
    release(); setError(''); setErrorMessageId('');
    const spoken = textForSpeech(text) || text.replace(/```/g, '').trim();
    if (!spoken) { setStatus('idle'); setMessageId(''); return true; }
    const controller = new AbortController(); request.current = controller;
    setMessageId(id); setStatus('preparing');
    try {
      const url = await synthesizeChatSpeech(spoken, profile, controller.signal);
      if (controller.signal.aborted || !allowed.current) return false;
      const audio = new Audio(url); player.current = audio;
      const completed = new Promise<boolean>(resolve => {
        settle.current = resolve;
        audio.onended = () => resolve(true);
        audio.onerror = () => { setError('Audio could not be played. Try Read aloud again.'); setErrorMessageId(id); resolve(false); };
      });
      await audio.play();
      if (controller.signal.aborted || !allowed.current) return false;
      setStatus('speaking');
      return await completed;
    } catch (cause) {
      if (!controller.signal.aborted && allowed.current) {
        const isNotAllowed = cause instanceof DOMException && cause.name === 'NotAllowedError';
        if (!isNotAllowed && typeof window !== 'undefined' && 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined') {
          try {
            const utterance = new SpeechSynthesisUtterance(spoken);
            const completed = new Promise<boolean>(resolve => {
              settle.current = resolve;
              utterance.onend = () => resolve(true);
              utterance.onerror = () => { setError('Audio could not be played. Try Read aloud again.'); setErrorMessageId(id); resolve(false); };
            });
            window.speechSynthesis.cancel();
            window.speechSynthesis.speak(utterance);
            setStatus('speaking');
            return await completed;
          } catch {
            // Fall through to error message below.
          }
        }
        const reason = cause instanceof Error ? cause.message : String(cause);
        if (isNotAllowed) {
          setError('Your browser blocked sound playback. Allow sound for this site, then click Read aloud again.');
        } else if (/edge/i.test(reason) && /\b403\b/.test(reason)) {
          setError('The Edge speech service rejected the request (HTTP 403). Choose a working provider in speech settings. For free local speech, install “sci pm install --extra piper”, select Piper, and restart the dashboard.');
        } else {
          setError(`Speech unavailable: ${reason.replace(/[.\s]+$/, '')}. Check this profile’s text-to-speech settings.`);
        }
        setErrorMessageId(id);
      }
      return false;
    } finally {
      if (request.current === controller) { release(); setStatus('idle'); setMessageId(''); }
    }
  }, [profile, release]);
  return { enabled, status, messageId, error, errorMessageId, speak, stop };
}
