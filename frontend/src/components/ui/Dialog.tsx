import { useEffect, useRef, type ReactNode } from "react";

import Button from "./Button";

export interface DialogProps {
  open: boolean;
  title: string;
  children?: ReactNode;
  /** Text of the confirming button. Without it the dialog only has a close button. */
  confirmLabel?: string;
  cancelLabel?: string;
  /** Red confirm button for actions that are hard to undo. */
  danger?: boolean;
  busy?: boolean;
  confirmDisabled?: boolean;
  onConfirm?: () => void;
  onClose: () => void;
}

/** Modal dialog on the native <dialog> element (focus trap and Esc come from the browser). */
export default function Dialog({
  open,
  title,
  children,
  confirmLabel,
  cancelLabel = "Cancel",
  danger = false,
  busy = false,
  confirmDisabled = false,
  onConfirm,
  onClose,
}: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onCancel={(event) => {
        if (busy) event.preventDefault();
      }}
      className="m-auto w-[min(92vw,34rem)] rounded-card bg-surface p-0 text-text shadow-xl backdrop:bg-nav/40"
    >
      {open && (
        <div className="flex max-h-[85vh] flex-col">
          <h2 className="px-6 pt-6 font-display text-lg font-semibold">{title}</h2>
          <div className="mt-3 overflow-y-auto px-6 text-sm leading-relaxed">{children}</div>
          <div className="mt-6 flex flex-wrap justify-end gap-2 border-t border-border px-6 py-4">
            <Button variant="secondary" onClick={onClose} disabled={busy}>
              {confirmLabel ? cancelLabel : "Close"}
            </Button>
            {confirmLabel && (
              <Button
                onClick={onConfirm}
                loading={busy}
                disabled={confirmDisabled}
                className={danger ? "bg-danger enabled:hover:bg-danger/90" : undefined}
              >
                {confirmLabel}
              </Button>
            )}
          </div>
        </div>
      )}
    </dialog>
  );
}
