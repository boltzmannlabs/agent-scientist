import { useEffect, useMemo, useRef, useState } from 'react';
import { Check, ChevronDown, Copy, LoaderCircle, Volume2, Square } from 'lucide-react';
import type { ChatSpeech } from './useChatSpeech';
import { ChatErrorBanner, ChatTranscriptNotice } from './ChatStatusBanner';
import AnimatedB from '@/components/boltzmann-ui/AnimatedB';
import { Markdown } from '@/components/Markdown';
import { copyTextToClipboard } from '@/lib/clipboard';
import type { WebChatState } from '@/lib/web-chat-state';
import type { ReactNode } from 'react';
import { useProfileScope } from '@/contexts/useProfileScope';
import { OutputFile } from '@/components/files/OutputFile';
import { BOLTZ_CREDITS_EVENT, stripBoltzmannUsageFooter } from '@/lib/boltzmann-usage-footer';
import { outputFilesInResult, outputFilesInResponse, type OutputFileReference, type OutputFileScope } from '@/lib/output-files';

interface ChatTranscriptProps { state: WebChatState; resuming?: boolean; children?: ReactNode; onSuggestion: (text: string) => void; active?: boolean; sessionId?: string; speech?: ChatSpeech; modelLabel?: string; compactWelcome?: boolean; welcomeTitle?: string; welcomeSubtitle?: string }
export function ChatTranscript({ state, resuming = false, children, onSuggestion, active = true, sessionId, speech, compactWelcome = false, welcomeTitle, welcomeSubtitle }: ChatTranscriptProps) {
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
  const parsedAssistantMessages = useMemo(() => {
    const byId = new Map<string, string>();
    let latestAvailableCredits: string | null = null;
    for (const message of state.messages) {
      if (message.role !== 'assistant') continue;
      const parsed = stripBoltzmannUsageFooter(message.text);
      byId.set(message.id, parsed.text);
      if (parsed.availableCredits !== null) {
        latestAvailableCredits = parsed.availableCredits;
      }
    }
    return { byId, latestAvailableCredits };
  }, [state.messages]);
  const parsedStream = useMemo(
    () => stripBoltzmannUsageFooter(state.stream),
    [state.stream],
  );
  const latestCredits = parsedStream.availableCredits ?? parsedAssistantMessages.latestAvailableCredits;
  useEffect(() => {
    if (!latestCredits || typeof window === 'undefined') return;
    window.dispatchEvent(new CustomEvent(BOLTZ_CREDITS_EVENT, { detail: { available: latestCredits } }));
  }, [latestCredits]);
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
      {state.messages.length === 0 && !state.stream && (resuming ? <div className="chat-resuming" role="status">
        <LoaderCircle size={18} className="chat-spinning" />
        <span>Loading conversation…</span>
      </div> : compactWelcome ? <div className="chat-welcome is-compact">
        <AnimatedB size={64} />
        <h1>{welcomeTitle || 'Side conversation'}</h1>
        <p>{welcomeSubtitle || 'Ask a follow-up or test a branch independently from your main conversation.'}</p>
      </div> : <div className="chat-welcome">
        <AnimatedB size={108} />
        <p className="chat-eyebrow">YOUR SCIENTIFIC WORKSPACE</p>
        <h1>What would you like to explore?</h1>
        <p>Ask a question, explore your research, or work through an idea together.</p>
        <div className="chat-suggestions">{[
          ['Explore the literature', 'Help me review the literature on '],
          ['Understand your data', 'Help me understand my dataset. Start by asking what data and files I have.'],
          ['Plan your next step', 'Help me plan my research. Ask about my objective and available resources first.'],
        ].map(([label, prompt]) => <button key={label} onClick={() => onSuggestion(prompt)}>{label}</button>)}</div>
      </div>)}
      {state.messages.map(message => {
        const displayText = message.role === 'assistant'
          ? (parsedAssistantMessages.byId.get(message.id) ?? message.text)
          : message.text;
        return message.role === 'tool' ? <div key={message.id}><details className="chat-tool">
        <summary>
          <span className={message.running ? 'tpc-ok is-running' : 'tpc-ok'}>
            {message.running ? <LoaderCircle size={12} className="chat-spinning" /> : <Check size={12} />}
          </span>
          <span className="tpc-meta">
            <span className="tpc-name">{message.name || 'Tool activity'}</span>
            {message.context && <small className="chat-tool-context tpc-cmd">{message.context}</small>}
          </span>
          <span className="chat-tool-state tpc-state">{message.running ? 'Running' : 'Finished'}</span>
          <ChevronDown size={14} className="chat-tool-chevron" />
        </summary>
        {message.summary && <p className="chat-tool-summary">{message.summary}</p>}
        <pre className="tpc-out">{message.text || (message.running ? 'Waiting for output…' : message.outputAvailable ? 'No output returned.' : 'Output is not available in this transcript.')}</pre>
      </details>{!message.running && <ToolFiles text={message.text} scope={fileScope} />}</div> : message.role === 'notice' ? <ChatTranscriptNotice key={message.id} text={displayText}>
        <div className="chat-message-content"><Markdown content={displayText} fileScope={fileScope} /></div>
      </ChatTranscriptNotice> : <article className={`chat-message chat-message--${message.role}`} key={message.id} aria-label={message.role === 'user' ? 'You' : 'Agent Scientist'}>
        <div className="chat-message-content">{message.role === 'user' ? <p>{displayText}</p> : <Markdown content={displayText} fileScope={fileScope} />}</div>
        {message.role === 'assistant' && <ResponseFiles text={displayText} known={artifacts.byMessage.get(message.id) || []} scope={fileScope} />}
        {message.role === 'assistant' && <div className="ai-foot">
          <button type="button" className="chat-copy ai-btn is-icon" aria-label="Copy response" title={copied === message.id ? 'Copied' : 'Copy'} data-tooltip={copied === message.id ? 'Copied' : 'Copy'} onClick={() => void copy(message.id, displayText)}>{copied === message.id ? <Check size={14} /> : <Copy size={14} />}</button>
          {speech && <button type="button" className="chat-copy ai-btn is-icon" aria-label={speech.messageId === message.id ? 'Stop reading aloud' : 'Read response aloud'} title={speech.messageId === message.id ? (speech.status === 'preparing' ? 'Preparing…' : 'Stop speech') : 'Read aloud'} data-tooltip={speech.messageId === message.id ? (speech.status === 'preparing' ? 'Preparing…' : 'Stop speech') : 'Read aloud'} disabled={!active || !speech.enabled}
            onClick={() => { if (speech.messageId === message.id) speech.stop(); else void speech.speak(displayText, message.id); }}>
            {speech.messageId === message.id ? (speech.status === 'preparing' ? <LoaderCircle size={14} className="chat-spinning" /> : <Square size={14} />) : <Volume2 size={14} />}
          </button>}
        </div>}
        {message.role === 'assistant' && speech?.error && speech.errorMessageId === message.id && (
          <ChatErrorBanner message={speech.error} />
        )}
      </article>;
      })}
      {parsedStream.text && <article className="chat-message chat-message--assistant" aria-label="Agent Scientist reply"><Markdown content={parsedStream.text} streaming={state.busy} fileScope={fileScope} /><ResponseFiles text={parsedStream.text} known={artifacts.current} scope={fileScope} /></article>}
      {state.busy && <p role="status" className="chat-progress"><LoaderCircle size={15} className="chat-spinning" />{state.status || 'Working…'}</p>}
      {children}
      {(state.error || copyError) && (
        <ChatErrorBanner message={state.error || copyError} />
      )}
      {speech?.error && !speech.errorMessageId && (
        <ChatErrorBanner message={speech.error} />
      )}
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
