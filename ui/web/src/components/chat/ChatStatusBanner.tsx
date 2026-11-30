import type { ReactNode } from "react";
import { AlertTriangle, Info, LoaderCircle, RefreshCw, WifiOff } from "lucide-react";

interface ChatConnectionBannerProps {
  loading: boolean;
  loadingText: string;
  disconnectedText: string;
  reconnectLabel: string;
  onReconnect: () => void;
}

export function ChatConnectionBanner({
  loading,
  loadingText,
  disconnectedText,
  reconnectLabel,
  onReconnect,
}: ChatConnectionBannerProps) {
  return (
    <div
      className={`chat-connection ${loading ? "is-loading" : "is-disconnected"}`}
      role="status"
    >
      <span className="chat-connection-ico" aria-hidden="true">
        {loading ? (
          <LoaderCircle size={15} className="chat-spinning" />
        ) : (
          <WifiOff size={15} />
        )}
      </span>
      <span className="chat-connection-text">
        {loading ? loadingText : disconnectedText}
      </span>
      {!loading && (
        <button
          type="button"
          className="chat-connection-btn"
          onClick={onReconnect}
        >
          <RefreshCw size={13} />
          <span>{reconnectLabel}</span>
        </button>
      )}
    </div>
  );
}

export function ChatTranscriptNotice({
  text,
  children,
}: {
  text: string;
  children: ReactNode;
}) {
  const isConnectionNotice = /connection|reconnect|backend/i.test(text);
  return (
    <article
      className="chat-message chat-message--notice"
      aria-label="Connection notice"
    >
      <span className="chat-notice-ico" aria-hidden="true">
        {isConnectionNotice ? <WifiOff size={14} /> : <Info size={14} />}
      </span>
      <div className="chat-notice-body">{children}</div>
    </article>
  );
}

export function ChatErrorBanner({ message }: { message: string }) {
  return (
    <div className="chat-error" role="alert">
      <span className="chat-error-ico" aria-hidden="true">
        <AlertTriangle size={15} />
      </span>
      <div className="chat-error-body">{message}</div>
    </div>
  );
}
