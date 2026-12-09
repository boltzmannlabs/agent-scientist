import { useEffect, useId, useRef, useState } from 'react';
import { ChevronDown, Monitor, RefreshCw } from 'lucide-react';

interface MoveChatNoticeProps {
  movable: boolean;
  moving: boolean;
  error: string;
  takeControl?: boolean;
  waiting: boolean;
  supportsWait?: boolean;
  ownerSurface?: string;
  onMove: (stopRunning?: boolean) => Promise<boolean>;
  onCheck: () => Promise<void>;
  onCancelWait: () => void;
}

// Only these holders are named; any other value falls back to the original wording.
const HOLDER_LABELS: Record<string, string> = { cli: 'the terminal', desktop: 'the desktop app' };

export function MoveChatNotice({ movable, moving, error, takeControl = false, waiting, supportsWait = false, ownerSurface, onMove, onCheck, onCancelWait }: MoveChatNoticeProps) {
  const [confirmStop, setConfirmStop] = useState(false);
  const keepRunning = useRef<HTMLButtonElement>(null);
  const stopTrigger = useRef<HTMLButtonElement>(null);
  const confirmationId = useId();
  useEffect(() => { if (confirmStop) keepRunning.current?.focus(); }, [confirmStop]);
  function cancelStop() { setConfirmStop(false); stopTrigger.current?.focus(); }
  // A chat held by the terminal or the desktop app has no transfer path here, so it is
  // only named for the reader. A verdict that offers any transfer keeps the original wording.
  const transferable = moving || waiting || movable || takeControl || supportsWait;
  const holder = !transferable ? HOLDER_LABELS[ownerSurface ?? ''] : undefined;
  const title = moving ? (waiting ? 'Waiting for this chat to finish' : takeControl ? 'Opening this chat here' : 'Stopping and moving this chat')
    : holder ? `This chat is open in ${holder}` : 'This chat is open elsewhere';
  const description = takeControl ? 'Continue in this window without interrupting the response or queued work.'
    : holder ? `Nothing is interrupted. Close this chat in ${holder} first, then open it here.`
      : supportsWait ? 'Work can keep running there. Open the chat here when it finishes.'
        : 'Keep using the other window. Update that SCI instance after its work finishes to enable safe transfers.';
  return <details className="chat-handoff chat-handoff-dropdown" open={!transferable} aria-label="Chat access">
    <summary><Monitor size={16} aria-hidden="true" className="chat-handoff-icon" /><span role="status">{title}</span>
      {error && <span className="chat-handoff-alert">Needs attention</span>}<ChevronDown size={15} aria-hidden="true" className="chat-handoff-chevron" /></summary>
    <div className="chat-handoff-content">
      <p>{moving && waiting ? 'Nothing has been interrupted. You can cancel waiting at any time.' : description}</p>
      <div className="chat-handoff-actions">
        {movable && (takeControl || supportsWait) && <button className="chat-handoff-primary" type="button" disabled={moving} onClick={() => void onMove(false)}>{takeControl ? 'Continue here' : 'Open when finished'}</button>}
        {moving && waiting && <button type="button" onClick={onCancelWait}>Cancel waiting</button>}
        <button type="button" disabled={moving} onClick={() => void onCheck()}><RefreshCw size={13} aria-hidden="true" />Check availability</button>
      </div>
      {error && <p className="chat-handoff-error" role="alert">{error}</p>}
      {movable && !takeControl && !moving && <details className="chat-handoff-options"><summary>Other options</summary>
        <button ref={stopTrigger} className="chat-handoff-stop" type="button" onClick={() => setConfirmStop(true)}>Stop and move…</button>
      </details>}
      {confirmStop && <div className="chat-handoff-confirm" role="group" aria-labelledby={confirmationId}
        onKeyDown={event => { if (event.key === 'Escape') { event.preventDefault(); cancelStop(); } }}>
        <h3 id={confirmationId}>Stop the current work?</h3>
        <p>This stops the current response and local subagents, then opens the saved chat here. Queued messages are cancelled. Remote scientific jobs may keep running.</p>
        <div className="chat-handoff-actions">
          <button ref={keepRunning} type="button" disabled={moving} onClick={cancelStop}>Keep running</button>
          <button className="chat-handoff-stop" type="button" disabled={moving} onClick={() => { setConfirmStop(false); void onMove(true); }}>Stop and move</button>
        </div>
      </div>}
    </div>
  </details>;
}
