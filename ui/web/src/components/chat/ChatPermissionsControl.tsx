import { useEffect, useRef, useState } from "react";
import { ShieldCheck } from "lucide-react";

export interface ChatPermissionsOptions {
  yolo: boolean;
  fast: boolean;
  onToggleYolo: () => void | Promise<void>;
  onSetFast: (mode: "normal" | "fast") => void | Promise<void>;
}

export function ChatPermissionsControl({
  permissions,
  iconSize = 16,
}: {
  permissions: ChatPermissionsOptions;
  iconSize?: number;
}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointerDown);
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  return (
    <div ref={rootRef} className="chat-composer-permissions">
      <button
        type="button"
        className={`chat-icon-button hc-chip ${permissions.yolo ? "is-active" : ""}`}
        aria-label="Permissions"
        title={permissions.yolo ? "Permissions (YOLO enabled)" : "Permissions"}
        aria-expanded={open}
        aria-pressed={permissions.yolo}
        onClick={() => setOpen((prev) => !prev)}
      >
        <ShieldCheck size={iconSize} />
      </button>

      {open && (
        <div
          className="chat-control-popover is-composer"
          role="dialog"
          aria-label="Permissions and model controls"
        >
          <strong>Permissions</strong>
          <p>YOLO skips approval prompts for guarded actions in this session.</p>
          <button
            type="button"
            className="chat-control-choice"
            onClick={() => {
              void permissions.onToggleYolo();
            }}
          >
            <ShieldCheck size={16} />
            {permissions.yolo
              ? "Turn YOLO off"
              : "Enable YOLO for this session"}
          </button>
          <label>
            Fast mode
            <select
              value={permissions.fast ? "fast" : "normal"}
              onChange={(event) =>
                void permissions.onSetFast(
                  event.target.value === "fast" ? "fast" : "normal",
                )
              }
            >
              <option value="normal">Normal</option>
              <option value="fast">Fast</option>
            </select>
          </label>
          <p>Choose reasoning effort in the model picker.</p>
        </div>
      )}
    </div>
  );
}
