import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router';
import { ArrowLeftRight, ChevronDown, MessageSquarePlus, PanelLeftOpen, RefreshCw, X, ShieldCheck, Target } from 'lucide-react';
import { ChatSessionList } from '@/components/ChatSessionList';
import { ModelPickerDialog } from '@/components/ModelPickerDialog';
import { ChatComposer } from '@/components/chat/ChatComposer';
import { ChatQueue } from '@/components/chat/ChatQueue';
import { ChatTranscript } from '@/components/chat/ChatTranscript';
import { ChatConnection } from '@/components/chat/ChatConnection';
import { ChatRequest } from '@/components/chat/ChatRequest';
import { MoveChatNotice } from '@/components/chat/MoveChatNotice';
import { useChatSpeech } from '@/components/chat/useChatSpeech';
import { readChatSession, rememberSession, useWebChat } from '@/components/chat/useWebChat';
import { useProfileScope } from '@/contexts/useProfileScope';
import { usePageHeader } from '@/contexts/usePageHeader';
import { readStoredWorkspace } from '@/lib/chat-workspaces';
import '@/components/chat/chat.css';

interface ChatPageProps { isActive?: boolean }
export default function ChatPage({ isActive = true }: ChatPageProps) {
  const { profile } = useProfileScope();
  const [scope, setScope] = useState(profile);
  const [, setParams] = useSearchParams();
  useEffect(() => {
    if (scope !== profile) {
      setParams(p => { const next = new URLSearchParams(p); next.set('profile', profile); next.delete('resume'); return next; }, { replace: true });
      setScope(profile);
    }
  }, [profile, scope, setParams]);
  if (scope !== profile) return <p role="status">Opening profile…</p>;
  return <ProfileChat key={profile} profile={profile} isActive={isActive} />;
}
interface ProfileChatProps { profile: string; isActive: boolean }
function ProfileChat({ profile, isActive }: ProfileChatProps) {
  const [params, setParams] = useSearchParams();
  const { setProfile } = useProfileScope();
  const requested = params.get('resume') || '';
  const previous = useRef(requested);
  const [target, setTarget] = useState(() => requested || readChatSession(profile));
  const [version, setVersion] = useState(0);
  const [workspace] = useState(() => readStoredWorkspace(profile));
  const { setTitle } = usePageHeader();
  useEffect(() => {
    if (isActive) { setTitle('Chat'); return () => setTitle(null); }
  }, [isActive, setTitle]);
  useEffect(() => {
    if (isActive && previous.current !== requested) {
      previous.current = requested; setTarget(requested); setVersion(v => v + 1);
    }
  }, [isActive, requested]);
  function newChat() {
    // Name main explicitly: an empty profile targets the serving backend,
    // which may itself be running under a different profile.
    rememberSession('default', '');
    setProfile('default');
    previous.current = '';
    setParams(p => { const next = new URLSearchParams(p); next.set('profile', 'default'); next.delete('resume'); return next; });
    setTarget(''); setVersion(v => v + 1);
  }
  return <ChatConversation key={`${target}:${version}`} active={isActive} profile={profile} resume={target} workspace={workspace} onNew={newChat} />;
}
interface ChatConversationProps { active: boolean; profile: string; resume: string; workspace: string; onNew: () => void }
function ChatConversation({ active, profile, resume, workspace, onNew }: ChatConversationProps) {
  const [cwd] = useState(workspace);
  const chat = useWebChat({ profile, resume, cwd });
  const [historyOpen, setHistoryOpen] = useState(false);
  const [modelPickerOpen, setModelPickerOpen] = useState(false);
  const [modelNotice, setModelNotice] = useState('');
  const [controlsOpen, setControlsOpen] = useState(false);
  const [statusOpen, setStatusOpen] = useState(false);
  const [sideOpen, setSideOpen] = useState(false);
  const [sideSelected, setSideSelected] = useState(false);
  const speech = useChatSpeech(profile, active && !sideSelected && chat.online && !chat.ownership && !chat.movedAway && !modelPickerOpen && !chat.requests.length && !chat.connection);
  const [sideVersion, setSideVersion] = useState(0);
  useEffect(() => {
    if (!active || !sideOpen) return;
    function switchChat(event: KeyboardEvent) {
      if (event.ctrlKey && !event.altKey && !event.metaKey && !event.repeat && !event.isComposing
          && (event.key === '/' || event.code === 'Slash')
          && !Array.from(document.querySelectorAll('[role="dialog"]')).some(dialog => !dialog.closest('[hidden]'))) {
        event.preventDefault(); setHistoryOpen(false); setSideSelected(selected => !selected);
      }
    }
    window.addEventListener('keydown', switchChat);
    return () => window.removeEventListener('keydown', switchChat);
  }, [active, sideOpen]);
  function openSide(text: string): boolean {
    if (!/^\/side\s*$/i.test(text)) return false;
    setHistoryOpen(false); setSideSelected(true);
    if (!sideOpen) { setSideVersion(value => value + 1); setSideOpen(true); }
    return true;
  }
  const activeRequest = chat.requests[0];
  const promptToolbar = <>
    <div className="chat-prompt-toolbar">
      <div className="chat-prompt-toolbar-group">
        <button type="button" className="chat-prompt-tool" aria-label={historyOpen ? 'Close chat history' : 'Open chat history'} title="Chat history" aria-expanded={historyOpen} onClick={() => setHistoryOpen(value => !value)}>{historyOpen ? <X size={16} /> : <PanelLeftOpen size={16} />}</button>
        <button type="button" className="chat-prompt-tool" aria-label="New chat" title="New chat" onClick={onNew}><MessageSquarePlus size={16} /></button>
      </div>
      <div className="chat-prompt-toolbar-spacer" />
      {sideOpen && <button type="button" className="chat-prompt-tool" aria-label="Switch to side conversation" aria-keyshortcuts="Control+/" title="Side conversation (Ctrl+/)" onClick={() => { setHistoryOpen(false); setSideSelected(true); }}><ArrowLeftRight size={15} /><span>Side</span></button>}
      <button type="button" className={`chat-prompt-tool ${chat.info.yolo ? 'is-active' : ''}`} aria-label="Permissions" title="Permissions" aria-expanded={controlsOpen} onClick={() => { setStatusOpen(false); setControlsOpen(value => !value); }}><ShieldCheck size={16} /><span>Permissions</span></button>
      <button type="button" className="chat-prompt-tool" aria-label="Status" title="Session status" aria-expanded={statusOpen} onClick={() => { setControlsOpen(false); setStatusOpen(value => !value); }}><Target size={16} /><span>Status</span></button>
    </div>
    {controlsOpen && <div className="chat-control-popover" role="dialog" aria-label="Permissions and model controls">
      <strong>Permissions</strong>
      <p>YOLO skips approval prompts for guarded actions in this session.</p>
      <button type="button" className="chat-control-choice" onClick={() => { void chat.setControl('yolo', chat.info.yolo ? 'off' : 'on'); }}><ShieldCheck size={16} />{chat.info.yolo ? 'Turn YOLO off' : 'Enable YOLO for this session'}</button>
      <label>Fast mode<select value={chat.info.fast ? 'fast' : 'normal'} onChange={event => void chat.setControl('fast', event.target.value)}><option value="normal">Normal</option><option value="fast">Fast</option></select></label>
      <p>Choose reasoning effort in the model picker.</p>
    </div>}
    {statusOpen && <div className="chat-control-popover chat-status-popover" role="status">
      <strong>Session status</strong><p>{chat.state.busy ? chat.state.status || 'Working…' : 'Ready'} · {chat.info.model || 'Model unknown'}</p>
      {chat.info.usage?.context_percent != null && <p>Context {Math.round(chat.info.usage.context_percent)}% used{chat.info.usage.context_estimated ? ' (estimated)' : ''}</p>}
      <p>Goal: {chat.control.goal?.title || 'No active goal'}</p>
      {chat.control.goal && <button type="button" className="chat-control-choice" onClick={() => void chat.controlAction(chat.control.goal?.status === 'paused' ? 'goal.resume' : 'goal.pause')}>
        {chat.control.goal.status === 'paused' ? 'Resume goal' : 'Pause goal'}
      </button>}
    </div>}
  </>;
  return <div className={`native-chat ${historyOpen ? 'native-chat--history-open' : ''}`}>
    {historyOpen && <button className="chat-history-backdrop" aria-label="Close chat history" onClick={() => setHistoryOpen(false)} />}
    <aside id="chat-history-panel" className="chat-history" aria-label="Chat history" aria-hidden={!historyOpen}><ChatSessionList refreshKey={chat.state.busy ? undefined : chat.state.messages.length} activeSessionId={chat.storedId} profile={profile} onNewChat={onNew} onPicked={() => setHistoryOpen(false)} /></aside>
    <section className="chat-main" aria-label="Chat with Agent Scientist">
      {sideOpen && <div className="chat-side-surface" hidden={!sideSelected}>
        <SideConversation key={sideVersion} active={active && sideSelected} profile={profile} cwd={cwd} parentSessionId={chat.sessionId}
          onSwitch={() => setSideSelected(false)} onClose={() => { setSideOpen(false); setSideSelected(false); }} />
      </div>}
      <div className="chat-main-surface" hidden={sideSelected}>
      {!chat.ownership && !chat.movedAway && (!chat.online || chat.loading) && <div className="chat-connection" role="status"><span>{chat.loading ? 'Connecting to your workspace…' : 'Waiting for the backend. Reconnecting automatically…'}</span>{!chat.loading && <button onClick={() => void chat.reconnect()}><RefreshCw size={14} />Reconnect</button>}</div>}
      {chat.ownership && <MoveChatNotice movable={chat.ownership.movable} moving={chat.moving} waiting={chat.waiting} supportsWait={chat.ownership.supports_wait} takeControl={chat.ownership.transfer_kind === 'take_control'} error={chat.moveError} onMove={chat.moveChat} onCheck={chat.reconnect} onCancelWait={chat.cancelWaiting} />}
      {chat.movedAway && <details className="chat-handoff chat-handoff-dropdown" aria-label="Chat access"><summary><span role="status">Read-only in this window</span><ChevronDown size={15} aria-hidden="true" className="chat-handoff-chevron" /></summary><div className="chat-handoff-content"><p>You’re controlling this conversation in another window. Its saved messages remain visible here.</p><div className="chat-handoff-actions"><button onClick={() => void chat.reconnect()}>Check availability</button></div></div></details>}
      <ChatTranscript state={chat.state} onSuggestion={chat.setPrefill} active={active && !sideSelected} sessionId={chat.storedId || undefined} speech={speech}>
        {chat.connection && chat.online && <ChatConnection key={chat.connection.op_id} operation={chat.connection} onAnswer={chat.answerConnection} />}
        {activeRequest && chat.online && <ChatRequest key={activeRequest.id} request={activeRequest} onAnswer={result => chat.answer(activeRequest, result)} />}
      </ChatTranscript>
      <ChatComposer active={active && !sideSelected && !modelPickerOpen && !activeRequest && !chat.connection && !chat.movedAway && !chat.ownership} disabled={!chat.online || chat.loading || chat.movedAway || !!chat.ownership} busy={chat.state.busy} prefill={chat.prefill}
        contextPercent={chat.info.usage?.context_percent ?? null}
        contextEstimated={Boolean(chat.info.usage?.context_estimated)}
        onCompact={() => void chat.send('/compact')}
        onQueue={text => openSide(text) ? Promise.resolve(true) : chat.send(text, [], true)}
        onSteer={text => openSide(text) ? Promise.resolve(true) : chat.steer(text)}
        commands={chat.commands}
        toolbar={promptToolbar}
        queue={<ChatQueue items={chat.queuedMessages} disabled={!chat.online || chat.loading || chat.movedAway || !!chat.ownership}
          onEdit={chat.changeQueued} onDelete={item => chat.changeQueued(item)} />}
        voice={{ profile, speech, state: chat.state }}
        modelLabel={chat.info.model || 'Choose model'} onChooseModel={() => { setModelNotice(''); setModelPickerOpen(true); }} onSend={async (text, files) => {
        if (/^\/(new|reset)\s*$/i.test(text)) { onNew(); return true; }
        if (openSide(text)) return true;
        return chat.send(text, files);
      }} onStop={chat.stop} />
      {modelNotice && <div className="chat-model-notice" role="status">{modelNotice}</div>}
      </div>
      {active && !sideSelected && modelPickerOpen && <ModelPickerDialog
        loader={chat.getModelOptions}
        reasoningEffort={chat.info.reasoning_effort}
        title="Choose model"
        onApply={async ({ provider, model, confirmExpensiveModel, persistGlobal, reasoningEffort }) => {
          const result = await chat.setModel(provider, model, confirmExpensiveModel, persistGlobal, reasoningEffort);
          if (!result.confirm_required) {
            setModelNotice(`${result.deferred ? `${model} will be used on the next message.` : `${result.value || model} is now active in this conversation.`}${persistGlobal ? (result.deferred ? ' The profile default will also be saved when applied.' : ' Also saved as the profile default.') : ''}`);
          }
          return result;
        }}
        onClose={() => setModelPickerOpen(false)}
      />}
    </section>
  </div>;
}

interface SideConversationProps { active: boolean; profile: string; cwd: string; parentSessionId: string; onSwitch: () => void; onClose: () => void }
function SideConversation({ active, profile, cwd, parentSessionId, onSwitch, onClose }: SideConversationProps) {
  const chat = useWebChat({ profile, resume: '', cwd, storageKey: `${profile}:side`, parentSessionId });
  const [modelPickerOpen, setModelPickerOpen] = useState(false);
  const [modelNotice, setModelNotice] = useState('');
  const speech = useChatSpeech(profile, active && chat.online && !chat.ownership && !chat.movedAway && !modelPickerOpen && !chat.requests.length && !chat.connection);
  const toolbar = <div className="chat-prompt-toolbar">
    <span className="chat-side-label">SIDE CONVERSATION</span>
    <span className="chat-prompt-toolbar-spacer" />
    <button type="button" className="chat-prompt-tool" aria-label="Switch to main conversation" aria-keyshortcuts="Control+/" title="Main conversation (Ctrl+/)" onClick={onSwitch}><ArrowLeftRight size={15} /><span>Main</span></button>
    <button type="button" className="chat-prompt-tool chat-prompt-close" aria-label="Close side conversation" title="Close side conversation" onClick={onClose}><X size={17} /></button>
  </div>;
  return <>
    {(!chat.online || chat.loading) && <div className="chat-connection" role="status"><span>{chat.loading ? 'Opening side conversation…' : 'Side chat disconnected. Main chat is unchanged.'}</span>{!chat.loading && <button onClick={() => void chat.reconnect()}><RefreshCw size={14} />Reconnect side chat</button>}</div>}
    <ChatTranscript state={chat.state} onSuggestion={chat.setPrefill} active={active} sessionId={chat.storedId || undefined} speech={speech} />
    {chat.connection && chat.online && <ChatConnection key={chat.connection.op_id} operation={chat.connection} onAnswer={chat.answerConnection} />}
    {chat.requests[0] && chat.online && <ChatRequest key={chat.requests[0].id} request={chat.requests[0]} onAnswer={result => chat.answer(chat.requests[0], result)} />}
    {modelNotice && <div className="chat-model-notice" role="status">{modelNotice}</div>}
    <ChatComposer active={active && !modelPickerOpen && !chat.requests.length && !chat.connection} disabled={!chat.online || chat.loading} busy={chat.state.busy} prefill={chat.prefill}
      contextPercent={chat.info.usage?.context_percent ?? null} contextEstimated={Boolean(chat.info.usage?.context_estimated)}
      queue={<ChatQueue items={chat.queuedMessages} disabled={!chat.online || chat.loading}
        onEdit={chat.changeQueued} onDelete={item => chat.changeQueued(item)} />}
      onCompact={() => void chat.send('/compact')} onQueue={text => chat.send(text, [], true)} onSteer={text => chat.steer(text)}
      commands={chat.commands}
      toolbar={toolbar}
      voice={{ profile, speech, state: chat.state }}
      modelLabel={chat.info.model || 'Choose model'}
      onChooseModel={() => { setModelNotice(''); setModelPickerOpen(true); }}
      onSend={(text, files) => chat.send(text, files)} onStop={chat.stop} />
    {active && modelPickerOpen && <ModelPickerDialog loader={chat.getModelOptions} title="Choose side-chat model" reasoningEffort={chat.info.reasoning_effort} sessionOnly
      onApply={async ({ provider, model, confirmExpensiveModel, reasoningEffort }) => {
        const result = await chat.setModel(provider, model, confirmExpensiveModel, false, reasoningEffort);
        if (!result.confirm_required) setModelNotice(result.deferred ? `${model} will be used on the next side-chat message.` : `${result.value || model} is now active in this side conversation.`);
        return result;
      }} onClose={() => setModelPickerOpen(false)} />}
  </>;
}
