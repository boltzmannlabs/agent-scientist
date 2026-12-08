import { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router';
import { ArrowLeftRight, GitBranch, X } from 'lucide-react';
import { ModelPickerDialog } from '@/components/ModelPickerDialog';
import { ChatLaunchpadBento, ChatLaunchpadHero } from '@/components/boltzmann-ui/ChatLaunchpad';
import { ChatComposer } from '@/components/chat/ChatComposer';
import { ChatQueue } from '@/components/chat/ChatQueue';
import { ChatConnectionBanner } from '@/components/chat/ChatStatusBanner';
import { ChatTranscript } from '@/components/chat/ChatTranscript';
import { ChatConnection } from '@/components/chat/ChatConnection';
import { ChatRequest } from '@/components/chat/ChatRequest';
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
  const [syncedRequested, setSyncedRequested] = useState(requested);
  const [target, setTarget] = useState(() => {
    if (typeof window !== 'undefined' && (window as { __boltzNewChatRequested?: boolean }).__boltzNewChatRequested) {
      (window as { __boltzNewChatRequested?: boolean }).__boltzNewChatRequested = false;
      rememberSession(profile, '');
      return '';
    }
    return requested || readChatSession(profile);
  });
  const [version, setVersion] = useState(0);
  const [workspace] = useState(() => readStoredWorkspace(profile));
  const { setTitle } = usePageHeader();
  useEffect(() => {
    if (isActive) { setTitle('Chat'); return () => setTitle(null); }
  }, [isActive, setTitle]);
  if (isActive && syncedRequested !== requested) {
    setSyncedRequested(requested);
    setTarget(requested);
    setVersion(v => v + 1);
  }
  useEffect(() => {
    const onNavNewChat = () => {
      if (typeof window !== 'undefined') {
        (window as { __boltzNewChatRequested?: boolean }).__boltzNewChatRequested = false;
      }
      rememberSession(profile, '');
      setSyncedRequested('');
      setParams(p => {
        if (!p.has('resume')) return p;
        const next = new URLSearchParams(p);
        next.delete('resume');
        return next;
      }, { replace: true });
      setTarget('');
      setVersion(v => v + 1);
    };
    window.addEventListener('boltz:new-chat', onNavNewChat);
    return () => window.removeEventListener('boltz:new-chat', onNavNewChat);
  }, [profile, setParams]);
  function newChat() {
    // Name main explicitly: an empty profile targets the serving backend,
    // which may itself be running under a different profile.
    rememberSession('default', '');
    setProfile('default');
    setSyncedRequested('');
    setParams(p => { const next = new URLSearchParams(p); next.set('profile', 'default'); next.delete('resume'); return next; });
    setTarget(''); setVersion(v => v + 1);
  }
  return <ChatConversation key={`${target}:${version}`} active={isActive} profile={profile} resume={target} workspace={workspace} onNew={newChat} />;
}
export interface ChatConversationProps { active: boolean; profile: string; resume: string; workspace: string; onNew: () => void }
export function ChatConversation({ active, profile, resume, workspace, onNew }: ChatConversationProps) {
  const [cwd] = useState(workspace);
  const chat = useWebChat({ profile, resume, cwd });
  const [modelPickerOpen, setModelPickerOpen] = useState(false);
  const [modelNotice, setModelNotice] = useState('');
  const [sideOpen, setSideOpen] = useState(false);
  const [sideSelected, setSideSelected] = useState(false);
  const speech = useChatSpeech(profile, active && !sideSelected && !modelPickerOpen && !chat.requests.length && !chat.connection);
  const [sideVersion, setSideVersion] = useState(0);
  const [sideInitialPrompt, setSideInitialPrompt] = useState('');
  useEffect(() => {
    if (!active || !sideOpen) return;
    function switchChat(event: KeyboardEvent) {
      if (event.ctrlKey && !event.altKey && !event.metaKey && !event.repeat && !event.isComposing
          && (event.key === '/' || event.code === 'Slash')
          && !Array.from(document.querySelectorAll('[role="dialog"]')).some(dialog => !dialog.closest('[hidden]'))) {
        event.preventDefault(); setSideSelected(selected => !selected);
      }
    }
    window.addEventListener('keydown', switchChat);
    return () => window.removeEventListener('keydown', switchChat);
  }, [active, sideOpen]);
  function openSide(text: string): boolean {
    const match = /^\/side(?:\s+([\s\S]+))?$/i.exec(text.trim());
    if (!match) return false;
    const prompt = match[1]?.trim() || '';
    if (prompt) setSideInitialPrompt(prompt);
    setSideSelected(true);
    if (!sideOpen) { setSideVersion(value => value + 1); setSideOpen(true); }
    return true;
  }
  const navigate = useNavigate();
  function openSession(id: string) {
    navigate(`/sessions?session=${encodeURIComponent(id)}`);
  }
  const activeRequest = chat.requests[0];
  const isEmptyLaunchpad =
    !resume &&
    chat.state.messages.length === 0 &&
    !chat.state.stream &&
    !chat.state.busy &&
    !activeRequest &&
    !chat.connection;
  const composerDisabled = !chat.online || chat.loading;
  const composerActive = active && !sideSelected && !modelPickerOpen && !activeRequest && !chat.connection;

  const mainToolbar = sideOpen ? (
    <div className="chat-prompt-toolbar is-main">
      <span className="chat-side-label">MAIN CONVERSATION</span>
      <span className="chat-prompt-toolbar-spacer" />
      <button
        type="button"
        className="chat-prompt-tool"
        aria-label="Switch to side conversation"
        aria-keyshortcuts="Control+/"
        title="Side conversation (Ctrl+/)"
        onClick={() => setSideSelected(true)}
      >
        <ArrowLeftRight size={14} />
        <span>Side</span>
      </button>
    </div>
  ) : null;

  const renderComposer = (variant: 'launchpad' | 'thread') => (
    <ChatComposer
      variant={variant}
      active={composerActive}
      disabled={composerDisabled}
      busy={chat.state.busy}
      prefill={chat.prefill}
      contextPercent={chat.info.usage?.context_percent ?? null}
      contextEstimated={Boolean(chat.info.usage?.context_estimated)}
      onCompact={() => void chat.send('/compact')}
      onQueue={text => openSide(text) ? Promise.resolve(true) : chat.send(text, [], true)}
      onSteer={text => openSide(text) ? Promise.resolve(true) : chat.steer(text)}
      commands={chat.commands}
      queue={<ChatQueue items={chat.queuedMessages} disabled={composerDisabled}
        onEdit={chat.changeQueued} onDelete={item => chat.changeQueued(item)} />}
      voice={{ profile, speech, state: chat.state }}
      permissions={{
        yolo: Boolean(chat.info.yolo),
        fast: Boolean(chat.info.fast),
        onToggleYolo: () => chat.setControl('yolo', chat.info.yolo ? 'off' : 'on'),
        onSetFast: mode => chat.setControl('fast', mode),
      }}
      modelLabel={chat.info.model || 'Choose model'}
      onChooseModel={() => { setModelNotice(''); setModelPickerOpen(true); }}
      onSend={async (text, files) => {
        if (/^\/(new|reset)\s*$/i.test(text)) { onNew(); return true; }
        if (openSide(text)) return true;
        return chat.send(text, files);
      }}
      onStop={chat.stop}
    />
  );

  return <div className="native-chat">
    <section className="chat-main" aria-label="Chat with Agent Scientist">
      {sideOpen && <div className="chat-side-surface" hidden={!sideSelected}>
        <SideConversation key={sideVersion} active={active && sideSelected} profile={profile} cwd={cwd} parentSessionId={chat.sessionId}
          initialPrompt={sideInitialPrompt} onInitialPromptConsumed={() => setSideInitialPrompt('')}
          onSwitch={() => setSideSelected(false)} onClose={() => { setSideOpen(false); setSideSelected(false); setSideInitialPrompt(''); }} />
      </div>}
      <div className="chat-main-surface" hidden={sideSelected}>
        {mainToolbar && (
          <div className="boltz-main-profile-bar">
            {mainToolbar}
          </div>
        )}
        {!chat.online && !chat.loading && (
          <ChatConnectionBanner
            loading={false}
            loadingText="Connecting to your workspace…"
            disconnectedText="Waiting for the backend. Reconnecting automatically…"
            reconnectLabel="Reconnect"
            onReconnect={() => void chat.reconnect()}
          />
        )}
        {chat.ownership && <MoveChatNotice movable={chat.ownership.movable} moving={chat.moving} waiting={chat.waiting} supportsWait={chat.ownership.supports_wait} ownerSurface={chat.ownership.owner_surface} takeControl={chat.ownership.transfer_kind === 'take_control'} error={chat.moveError} onMove={chat.moveChat} onCheck={chat.reconnect} onCancelWait={chat.cancelWaiting} />}
        {chat.movedAway && <details className="chat-handoff chat-handoff-dropdown" aria-label="Chat access"><summary><span role="status">Read-only in this window</span><ChevronDown size={15} aria-hidden="true" className="chat-handoff-chevron" /></summary><div className="chat-handoff-content"><p>You’re controlling this conversation in another window. Its saved messages remain visible here.</p><div className="chat-handoff-actions"><button onClick={() => void chat.reconnect()}>Check availability</button></div></div></details>}

        <div className="chat-split">

          <div className={isEmptyLaunchpad ? 'boltz-launchpad' : 'flex min-h-0 flex-1 flex-col'}>
            <div className={isEmptyLaunchpad ? 'boltz-hero-card' : 'conv-pane'}>
              {isEmptyLaunchpad ? (
                <ChatLaunchpadHero />
              ) : (
                <ChatTranscript
                  state={chat.state}
                  resuming={Boolean(resume) && chat.loading}
                  onSuggestion={chat.setPrefill}
                  active={active && !sideSelected}
                  sessionId={chat.storedId || undefined}
                  speech={speech}
                  modelLabel={chat.info.model || undefined}
                >
                  {chat.connection && chat.online && <ChatConnection key={chat.connection.op_id} operation={chat.connection} onAnswer={chat.answerConnection} />}
                  {activeRequest && chat.online && <ChatRequest key={activeRequest.id} request={activeRequest} onAnswer={result => chat.answer(activeRequest, result)} />}
                </ChatTranscript>
              )}
              <div className={isEmptyLaunchpad ? 'w-full shrink-0' : 'thread-composer'}>
                {renderComposer(isEmptyLaunchpad ? 'launchpad' : 'thread')}
              </div>
            </div>
            {isEmptyLaunchpad && (
              <ChatLaunchpadBento
                profile={profile}
                onSuggestion={chat.setPrefill}
                onOpenSession={openSession}
              />
            )}
            {modelNotice && <div className="chat-model-notice" role="status">{modelNotice}</div>}
          </div>
        </div>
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

interface SideConversationProps { active: boolean; profile: string; cwd: string; parentSessionId: string; initialPrompt?: string; onInitialPromptConsumed?: () => void; onSwitch: () => void; onClose: () => void }
function SideConversation({ active, profile, cwd, parentSessionId, initialPrompt, onInitialPromptConsumed, onSwitch, onClose }: SideConversationProps) {
  const chat = useWebChat({ profile, resume: '', cwd, storageKey: `${profile}:side`, parentSessionId });
  const [modelPickerOpen, setModelPickerOpen] = useState(false);
  const [modelNotice, setModelNotice] = useState('');
  const sentInitialPrompt = useRef('');
  const sendSideMessage = chat.send;
  useEffect(() => {
    if (!initialPrompt || !chat.online || chat.loading || sentInitialPrompt.current === initialPrompt) return;
    sentInitialPrompt.current = initialPrompt;
    onInitialPromptConsumed?.();
    void sendSideMessage(initialPrompt, []);
  }, [initialPrompt, chat.online, chat.loading, onInitialPromptConsumed, sendSideMessage]);
  const speech = useChatSpeech(profile, active && !modelPickerOpen && !chat.requests.length && !chat.connection);
  return <>
    <div className="chat-side-header">
      <div className="chat-side-header-left">
        <span className="chat-side-badge"><GitBranch size={13} aria-hidden="true" />SIDE CONVERSATION</span>
        <span className="chat-side-hint">Independent branch · main chat stays untouched</span>
      </div>
      <div className="chat-side-header-actions">
        <button type="button" className="chat-prompt-tool" aria-label="Switch to main conversation" aria-keyshortcuts="Control+/" title="Main conversation (Ctrl+/)" onClick={onSwitch}><ArrowLeftRight size={14} /><span>Main</span></button>
        <button type="button" className="chat-prompt-tool chat-prompt-close" aria-label="Close side conversation" title="Close side conversation" onClick={onClose}><X size={15} /></button>
      </div>
    </div>
    {(!chat.online || chat.loading) && (
      <ChatConnectionBanner
        loading={chat.loading}
        loadingText="Opening side conversation…"
        disconnectedText="Side chat disconnected. Main chat is unchanged."
        reconnectLabel="Reconnect side chat"
        onReconnect={() => void chat.reconnect()}
      />
    )}
    <div className="conv-pane">
      <ChatTranscript
        state={chat.state}
        onSuggestion={chat.setPrefill}
        active={active}
        sessionId={chat.storedId || undefined}
        speech={speech}
        compactWelcome
        welcomeTitle="Side conversation"
        welcomeSubtitle="Explore an alternative hypothesis or quick follow-up without changing your main thread."
      />
      {chat.connection && chat.online && <ChatConnection key={chat.connection.op_id} operation={chat.connection} onAnswer={chat.answerConnection} />}
      {chat.requests[0] && chat.online && <ChatRequest key={chat.requests[0].id} request={chat.requests[0]} onAnswer={result => chat.answer(chat.requests[0], result)} />}
      {modelNotice && <div className="chat-model-notice" role="status">{modelNotice}</div>}
      <div className="thread-composer">
        <ChatComposer active={active && !modelPickerOpen && !chat.requests.length && !chat.connection} disabled={!chat.online || chat.loading} busy={chat.state.busy} prefill={chat.prefill}
          contextPercent={chat.info.usage?.context_percent ?? null} contextEstimated={Boolean(chat.info.usage?.context_estimated)}
          queue={<ChatQueue items={chat.queuedMessages} disabled={!chat.online || chat.loading}
            onEdit={chat.changeQueued} onDelete={item => chat.changeQueued(item)} />}
          onCompact={() => void chat.send('/compact')} onQueue={text => chat.send(text, [], true)} onSteer={text => chat.steer(text)}
          commands={chat.commands}
          voice={{ profile, speech, state: chat.state }}
          permissions={{
            yolo: Boolean(chat.info.yolo),
            fast: Boolean(chat.info.fast),
            onToggleYolo: () => chat.setControl('yolo', chat.info.yolo ? 'off' : 'on'),
            onSetFast: mode => chat.setControl('fast', mode),
          }}
          modelLabel={chat.info.model || 'Choose model'}
          onChooseModel={() => { setModelNotice(''); setModelPickerOpen(true); }}
          onSend={(text, files) => chat.send(text, files)} onStop={chat.stop} />
      </div>
    </div>
    {active && modelPickerOpen && <ModelPickerDialog loader={chat.getModelOptions} title="Choose side-chat model" reasoningEffort={chat.info.reasoning_effort} sessionOnly
      onApply={async ({ provider, model, confirmExpensiveModel, reasoningEffort }) => {
        const result = await chat.setModel(provider, model, confirmExpensiveModel, false, reasoningEffort);
        if (!result.confirm_required) setModelNotice(result.deferred ? `${model} will be used on the next side-chat message.` : `${result.value || model} is now active in this side conversation.`);
        return result;
      }} onClose={() => setModelPickerOpen(false)} />}
  </>;
}
