import { useEffect, useMemo, useRef, useState } from 'react';
import { Check, ChevronDown, Copy, LoaderCircle } from 'lucide-react';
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

interface ChatTranscriptProps { state: WebChatState; resuming?: boolean; children?: ReactNode; onSuggestion: (text: string) => void; sessionId?: string; modelLabel?: string; compactWelcome?: boolean; welcomeTitle?: string; welcomeSubtitle?: string }
export function ChatTranscript({ state, resuming = false, children, onSuggestion, sessionId, compactWelcome = false, welcomeTitle, welcomeSubtitle }: ChatTranscriptProps) {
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
  const [openTools, setOpenTools] = useState<Record<string, boolean>>({});
  const turnToolsAfterMessage = useMemo(() => {
    const map = new Map<string, { ids: string[]; names: string[] }>();
    let turnIds: string[] = [];
    let turnNames: string[] = [];
    let hasRunning = false;
    let lastToolId = '';
    const flush = () => {
      if (turnIds.length > 0 && !hasRunning && lastToolId) {
        map.set(lastToolId, { ids: turnIds, names: turnNames });
      }
      turnIds = [];
      turnNames = [];
      hasRunning = false;
      lastToolId = '';
    };
    for (const message of state.messages) {
      if (message.role === 'user') {
        flush();
      } else if (message.role === 'tool') {
        turnIds.push(message.id);
        turnNames.push(message.name || 'Tool activity');
        if (message.running) hasRunning = true;
        lastToolId = message.id;
      }
    }
    flush();
    return map;
  }, [state.messages]);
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
        const turnSummary = message.role === 'tool' ? turnToolsAfterMessage.get(message.id) : undefined;
        const allTurnOpen = turnSummary ? turnSummary.ids.every(id => Boolean(openTools[id])) : false;
        const isToolOpen = Boolean(openTools[message.id]);
        return message.role === 'tool' ? <div key={message.id}><details
          className="chat-tool"
          open={isToolOpen}
          onToggle={e => {
            const nextOpen = (e.currentTarget as HTMLDetailsElement).open;
            setOpenTools(prev => prev[message.id] === nextOpen ? prev : { ...prev, [message.id]: nextOpen });
          }}
        >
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
      </details>{!message.running && <ToolFiles text={message.text} scope={fileScope} />}{turnSummary && (
        <div className="chat-steps-summary" role="status">
          <span className="chat-steps-summary-label">
            <Check size={12} />
            {turnSummary.ids.length} {turnSummary.ids.length === 1 ? 'step' : 'steps'} completed ({turnSummary.names.join(', ')})
          </span>
          <button
            type="button"
            className="chat-steps-toggle"
            onClick={() => setOpenTools(prev => {
              const next = { ...prev };
              for (const id of turnSummary.ids) next[id] = !allTurnOpen;
              return next;
            })}
          >
            {allTurnOpen ? 'Collapse all steps' : 'Expand all steps'}
          </button>
        </div>
      )}</div> : message.role === 'notice' ? <ChatTranscriptNotice key={message.id} text={displayText}>
        <div className="chat-message-content"><Markdown content={displayText} fileScope={fileScope} /></div>
      </ChatTranscriptNotice> : <article className={`chat-message chat-message--${message.role}`} key={message.id} aria-label={message.role === 'user' ? 'You' : 'Agent Scientist'}>
        <div className="chat-message-content">{message.role === 'user' ? <p>{displayText}</p> : <Markdown content={displayText} fileScope={fileScope} />}</div>
        {message.role === 'assistant' && <ResponseFiles text={displayText} known={artifacts.byMessage.get(message.id) || []} scope={fileScope} />}
        {message.role === 'assistant' && <div className="ai-foot">
          <button type="button" className="chat-copy ai-btn is-icon" aria-label="Copy response" title={copied === message.id ? 'Copied' : 'Copy'} data-tooltip={copied === message.id ? 'Copied' : 'Copy'} onClick={() => void copy(message.id, displayText)}>{copied === message.id ? <Check size={14} /> : <Copy size={14} />}</button>
        </div>}
      </article>;
      })}
      {parsedStream.text && <article className="chat-message chat-message--assistant" aria-label="Agent Scientist reply"><Markdown content={parsedStream.text} streaming={state.busy} fileScope={fileScope} /><ResponseFiles text={parsedStream.text} known={artifacts.current} scope={fileScope} /></article>}
      {state.busy && <p role="status" className="chat-progress"><LoaderCircle size={15} className="chat-spinning" />{state.status || 'Working…'}</p>}
      {children}
      {(state.error || copyError) && (
        <ChatErrorBanner message={state.error || copyError} />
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
