import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router';
import { Headphones, Mic, MicOff, Square, Volume2, VolumeX, X } from 'lucide-react';
import type { WebChatState } from '@/lib/web-chat-state';
import type { ChatSpeech } from './useChatSpeech';
import { useChatRecorder } from './useChatRecorder';

export interface ChatVoiceOptions { profile: string; speech: ChatSpeech; state: WebChatState }
interface ChatVoiceControlsProps extends ChatVoiceOptions {
  enabled: boolean;
  canConverse: boolean;
  onDraft: (text: string) => void;
  onSend: (text: string) => Promise<boolean>;
}

export function ChatVoiceControls({ profile, speech, state, enabled, canConverse, onDraft, onSend }: ChatVoiceControlsProps) {
  const [conversation, setConversation] = useState(false);
  const [awaiting, setAwaiting] = useState(false);
  const [readReplies, setReadReplies] = useState(false);
  const [error, setError] = useState('');
  const mode = useRef(false);
  const baseline = useRef('');
  const lastRead = useRef('');
  const operation = useRef(0);
  const reply = state.messages.findLast(message => message.role === 'assistant');
  const recorder = useChatRecorder({ profile, enabled, onTranscript: text => {
    if (!mode.current) { onDraft(text); return; }
    if (text.startsWith('/')) {
      mode.current = false; setConversation(false); onDraft(text);
      setError('Review and send slash commands yourself. Voice conversation has stopped.'); return;
    }
    baseline.current = reply?.id || ''; setAwaiting(true);
    const token = operation.current;
    void onSend(text).then(ok => {
      if (token !== operation.current) return;
      if (!ok) { mode.current = false; setConversation(false); setAwaiting(false); onDraft(text); setError('The message was not sent. Your transcript is in the draft.'); }
    }).catch(() => {
      if (token !== operation.current) return;
      mode.current = false; setConversation(false); setAwaiting(false); onDraft(text);
      setError('Sending was not confirmed. Check the conversation before sending again.');
    });
  } });
  const { start, finish, cancel, status, elapsed, error: recordingError } = recorder;
  const { speak, stop, status: speechStatus, error: speechError } = speech;

  useEffect(() => {
    mode.current = false; operation.current++; setConversation(false); setAwaiting(false); setReadReplies(false); setError('');
    return () => { mode.current = false; operation.current++; };
  }, [enabled, profile]);
  useEffect(() => {
    if (recordingError || speechError) { mode.current = false; setConversation(false); setAwaiting(false); }
  }, [recordingError, speechError]);
  useEffect(() => {
    if (speechStatus !== 'idle' && (status === 'recording' || status === 'requesting')) {
      cancel(); mode.current = false; setConversation(false);
    }
  }, [speechStatus, status, cancel]);
  useEffect(() => {
    if (!enabled || !mode.current || !awaiting || state.busy) return;
    if (state.error || state.status === 'Stopped') {
      mode.current = false; setConversation(false); setAwaiting(false);
      setError('Voice conversation paused because the response stopped or failed.'); return;
    }
    if (!reply || reply.id === baseline.current) return;
    setAwaiting(false); lastRead.current = reply.id;
    const token = operation.current;
    void speak(reply.text, reply.id).then(ok => {
      if (token !== operation.current || !mode.current) return;
      if (ok) void start(true).then(started => { if (!started && token === operation.current) { mode.current = false; setConversation(false); } });
      else { mode.current = false; setConversation(false); }
    });
  }, [enabled, awaiting, state.busy, state.error, state.status, reply, speak, start]);
  useEffect(() => {
    if (!enabled || !readReplies || mode.current || state.busy || state.error || state.status === 'Stopped' || !reply || lastRead.current === reply.id) return;
    lastRead.current = reply.id;
    void speak(reply.text, reply.id);
  }, [enabled, readReplies, state.busy, state.error, state.status, reply, speak]);

  function endConversation() {
    mode.current = false; operation.current++; setConversation(false); setAwaiting(false); cancel(); stop();
  }
  function beginConversation() {
    if (!enabled || !canConverse || state.busy || status !== 'idle') return;
    stop(); setError(''); mode.current = true; setConversation(true);
    const token = ++operation.current;
    void start(true).then(ok => { if (!ok && token === operation.current) { mode.current = false; setConversation(false); } });
  }
  const labels = {
    idle: conversation ? awaiting ? 'Waiting for the reply…' : speechStatus === 'preparing' ? 'Preparing speech…' : 'Speaking…' : '',
    requesting: 'Waiting for microphone permission…', recording: `Listening · ${elapsed}s`, transcribing: 'Transcribing…',
  };
  return <div className="chat-voice-controls" role="group" aria-label="Voice controls">
    <button type="button" className="chat-icon-button" disabled={!enabled || status === 'transcribing' || status === 'requesting' || conversation}
      aria-label={status === 'recording' ? 'Stop recording' : 'Dictate message'} title="Dictate into the draft; review before sending"
      aria-pressed={status === 'recording'} onClick={() => {
        setError(''); if (status === 'recording') finish(); else { stop(); void start(); }
      }}>{status === 'recording' ? <Square size={18} /> : <Mic size={19} />}</button>
    <button type="button" className="chat-icon-button" aria-label={conversation ? 'End voice conversation' : 'Start voice conversation'}
      title={conversation ? 'End voice; the agent task keeps running' : 'Talk to SCI and hear its replies. Send or clear your draft first.'}
      aria-pressed={conversation} disabled={!conversation && (!enabled || !canConverse || state.busy || status !== 'idle')}
      onClick={conversation ? endConversation : beginConversation}>{conversation ? <MicOff size={19} /> : <Headphones size={19} />}</button>
    {conversation && status === 'recording' && <button type="button" onClick={finish} aria-label="Finish speaking">Done speaking</button>}
    {!conversation && status !== 'idle' && <button type="button" className="chat-icon-button" aria-label="Cancel recording" onClick={cancel}><X size={17} /></button>}
    <button type="button" className="chat-icon-button" aria-label="Read new replies aloud" title="Read new replies aloud" aria-pressed={readReplies} disabled={!enabled}
      onClick={() => { lastRead.current = reply?.id || ''; setReadReplies(value => !value); if (readReplies) stop(); }}>
      {readReplies ? <Volume2 size={19} /> : <VolumeX size={19} />}
    </button>
    {speechStatus !== 'idle' && <button type="button" onClick={() => { if (conversation) endConversation(); else stop(); }} aria-label="Stop speech">Stop speech</button>}
    {labels[status] && <span role="status" className="chat-voice-status">{labels[status]}</span>}
    {(error || recordingError) && <p role="alert" className="chat-voice-error">{error || recordingError}</p>}
    {(recordingError || speechError) && <Link className="chat-voice-settings" to={`/config?profile=${encodeURIComponent(profile)}`}>Open speech settings</Link>}
  </div>;
}
