import { useState } from 'react';
import { ChevronDown, Pencil, Trash2 } from 'lucide-react';
import type { PromptQueueItem } from '@sci/shared';

interface ChatQueueProps {
  items: PromptQueueItem[];
  disabled: boolean;
  onEdit: (item: PromptQueueItem, text: string) => Promise<void>;
  onDelete: (item: PromptQueueItem) => Promise<void>;
}

export function ChatQueue({ items, disabled, onEdit, onDelete }: ChatQueueProps) {
  const [editing, setEditing] = useState<PromptQueueItem | null>(null);
  const [draft, setDraft] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  async function change(action: () => Promise<void>) {
    setPending(true); setError('');
    try { await action(); setEditing(null); }
    catch (failure) { setError(failure instanceof Error ? failure.message : String(failure)); }
    finally { setPending(false); }
  }
  const current = editing && items.find(item => item.id === editing.id);
  return <>
    {error && <p className="chat-error" role="alert">{error}</p>}
    {items.length > 0 && <details className="chat-queue">
      <summary><span>Queued messages ({items.length})</span><ChevronDown size={14} aria-hidden="true" /></summary>
      <p>Runs after the current response. You can change messages until they start.</p>
      <ol>{items.map(item => <li key={item.id}>
        {current?.id === item.id ? <div className="chat-queue-editor">
          <textarea aria-label="Edit queued message" value={draft} disabled={disabled || pending} onChange={event => setDraft(event.target.value)} />
          <div><button type="button" disabled={disabled || pending || !draft.trim()} onClick={() => void change(() => onEdit(editing!, draft.trim()))}>Save</button>
            <button type="button" disabled={pending} onClick={() => setEditing(null)}>Cancel</button></div>
        </div> : <>
          <span className="chat-queue-preview">{item.text}{item.attachments ? ` · ${item.attachments} attachment(s)` : ''}</span>
          <button type="button" aria-label={`Edit queued message: ${item.text}`} title="Edit queued message" disabled={disabled || pending || !item.editable}
            onClick={() => { setEditing(item); setDraft(item.text); setError(''); }}><Pencil size={14} /></button>
          <button type="button" aria-label={`Delete queued message: ${item.text}`} title="Delete queued message" disabled={disabled || pending || !item.editable}
            onClick={() => void change(() => onDelete(item))}><Trash2 size={14} /></button>
        </>}
      </li>)}</ol>
    </details>}
  </>;
}
