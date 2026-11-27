import { useEffect, useMemo, useRef, useState } from 'react';
import { Check, ChevronDown, Copy, LoaderCircle, Volume2, Square } from 'lucide-react';
import type { ChatSpeech } from './useChatSpeech';
import { BoltzmannParticleLogo } from '@/components/BoltzmannParticleLogo';
import { Markdown } from '@/components/Markdown';
import { copyTextToClipboard } from '@/lib/clipboard';
import type { WebChatState } from '@/lib/web-chat-state';
import type { ReactNode } from 'react';
import { useProfileScope } from '@/contexts/useProfileScope';
import { OutputFile } from '@/components/files/OutputFile';
import { outputFilesInResult, outputFilesInResponse, type OutputFileReference, type OutputFileScope } from '@/lib/output-files';

interface ChatTranscriptProps { state: WebChatState; children?: ReactNode; onSuggestion: (text: string) => void; active?: boolean; sessionId?: string; speech?: ChatSpeech }
export function ChatTranscript({ state, children, onSuggestion, active = true, sessionId, speech }: ChatTranscriptProps) {
  const { profile, currentProfile } = useProfileScope();
  const fileScope = useMemo(() => ({ profile: profile || currentProfile, sessionId }), [profile, currentProfile, sessionId]);
  const artifacts = useMemo(() => {
    let current: OutputFileReference[] = [];
    const byMessage = new Map<string, OutputFileReference[]>();
    for (const message of state.messages) {
      if (message.role === 'user') current = [];
      if (message.role === 'tool' && !message.running) current = [...current, ...outputFilesInResult(message.text)];
      byMessage.set(message.id, current);
    }
    return { byMessage, current };
  }, [state.messages]);
  const scroll = useRef<HTMLDivElement>(null);
  const pinned = useRef(true);
  const [copied, setCopied] = useState('');
  const [copyError, setCopyError] = useState('');
  useEffect(() => {
    if (!scroll.current) return;
    // Empty-chat connection updates must not scroll the welcome logo out of view.
    if (state.messages.length === 0 && !state.stream) scroll.current.scrollTop = 0;
    else if (pinned.current) scroll.current.scrollTop = scroll.current.scrollHeight;
  }, [state.messages, state.stream, state.status, children]);
  async function copy(id: string, text: string) {
    try { if (!await copyTextToClipboard(text)) throw new Error('Clipboard unavailable'); setCopied(id); setCopyError(''); }
    catch { setCopyError('Could not copy. Select the response text and copy it manually.'); }
  }
  return <div className="chat-scroll" ref={scroll} onScroll={() => {
    const e = scroll.current; if (e) pinned.current = e.scrollHeight - e.scrollTop - e.clientHeight < 100;
  }}>
    <div className="chat-transcript" role="log" aria-label="Conversation" aria-live="off">
      {state.messages.length === 0 && !state.stream && <div className="chat-welcome">
        <BoltzmannParticleLogo active={active && !state.busy} />
        <p className="chat-eyebrow">YOUR SCIENTIFIC WORKSPACE</p>
        <h1>What would you like to explore?</h1>
        <p>Ask a question, explore your research, or work through an idea together.</p>
        <div className="chat-suggestions">{[
          ['Explore the literature', 'Help me review the literature on '],
          ['Understand your data', 'Help me understand my dataset. Start by asking what data and files I have.'],
          ['Plan your next step', 'Help me plan my research. Ask about my objective and available resources first.'],
        ].map(([label, prompt]) => <button key={label} onClick={() => onSuggestion(prompt)}>{label}</button>)}</div>
      </div>}
      {state.messages.map(message => message.role === 'tool' ? <div key={message.id}><details className="chat-tool">
        <summary>{message.running ? <LoaderCircle size={15} className="chat-spinning" /> : <Check size={15} />}<span>{message.name || 'Tool activity'}{message.context && <small className="chat-tool-context">{message.context}</small>}</span><span className="chat-tool-state">{message.running ? 'Running' : 'Finished'}</span><ChevronDown size={14} /></summary>
        {message.summary && <p className="chat-tool-summary">{message.summary}</p>}
        <pre>{message.text || (message.running ? 'Waiting for output…' : message.outputAvailable ? 'No output returned.' : 'Output is not available in this transcript.')}</pre>
      </details>{!message.running && <ToolFiles text={message.text} scope={fileScope} />}</div> : <article className={`chat-message chat-message--${message.role}`} key={message.id} aria-label={message.role === 'user' ? 'You' : 'Agent Scientist'}>
        {message.role === 'assistant' && <div className="chat-speaker">Agent Scientist</div>}
        <div className="chat-message-content">{message.role === 'user' ? <p>{message.text}</p> : <Markdown content={message.text} />}</div>
        {message.role === 'assistant' && <ResponseFiles text={message.text} known={artifacts.byMessage.get(message.id) || []} scope={fileScope} />}
        {message.role === 'assistant' && <button className="chat-copy" aria-label="Copy response" onClick={() => void copy(message.id, message.text)}>{copied === message.id ? <Check size={14} /> : <Copy size={14} />}{copied === message.id ? 'Copied' : 'Copy'}</button>}
        {message.role === 'assistant' && speech && <button className="chat-copy" aria-label={speech.messageId === message.id ? 'Stop reading aloud' : 'Read response aloud'} disabled={!active || !speech.enabled}
          onClick={() => { if (speech.messageId === message.id) speech.stop(); else void speech.speak(message.text, message.id); }}>
          {speech.messageId === message.id ? <Square size={14} /> : <Volume2 size={14} />}{speech.messageId === message.id ? speech.status === 'preparing' ? 'Preparing…' : 'Stop speech' : 'Read aloud'}
        </button>}
      </article>)}
      {state.stream && <article className="chat-message chat-message--assistant" aria-label="Agent Scientist reply"><div className="chat-speaker">Agent Scientist</div><Markdown content={state.stream} streaming={state.busy} /><ResponseFiles text={state.stream} known={artifacts.current} scope={fileScope} /></article>}
      {state.busy && <p role="status" className="chat-progress"><LoaderCircle size={15} className="chat-spinning" />{state.status || 'Working…'}</p>}
      {children}
      {(state.error || copyError) && <div className="chat-error" role="alert">{state.error || copyError}</div>}
      {speech?.error && <div className="chat-error" role="alert">{speech.error}</div>}
    </div>
  </div>;
}

function ResponseFiles({ text, known, scope }: { text: string; known: OutputFileReference[]; scope: OutputFileScope }) {
  const files = useMemo(() => outputFilesInResponse(text, known), [text, known]);
  return files.length ? <div aria-label="Result files" className="flex flex-wrap gap-2 py-2">
    {files.map(file => <OutputFile key={file.path} file={file} scope={scope} />)}
  </div> : null;
}

function ToolFiles({ text, scope }: { text: string; scope: OutputFileScope }) {
  const files = useMemo(() => outputFilesInResult(text), [text]);
  return files.length ? <div aria-label="Files referenced by tool result" className="flex flex-wrap gap-2 py-2">
    {files.map(file => <OutputFile key={file.path} file={file} scope={scope} />)}
    {files.length === 20 && <small>Up to 20 references shown. Use Show in Files to browse the complete folder.</small>}
  </div> : null;
}
