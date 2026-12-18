import { useState } from "react";

import { Dialog, FormMessage, Input } from "../ui";
import { api } from "../../services/api";
import { errorMessage } from "../../services/apiClient";

/** The signed-in user changes the password, e.g. after the Housing Office gave a temporary one. */
export default function ChangePasswordDialog({ onClose }: { onClose: () => void }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  const problem =
    next && (next.length < 8 || !/[A-Za-z]/.test(next) || !/\d/.test(next))
      ? "At least 8 characters, with a letter and a number."
      : repeat && repeat !== next
        ? "The passwords are not the same."
        : null;

  const confirm = async () => {
    if (done) return onClose();
    setBusy(true);
    setError(null);
    try {
      await api.auth.changePassword(current, next);
      setDone(true);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog
      open
      title="Change password"
      confirmLabel={done ? "Done" : "Save password"}
      busy={busy}
      confirmDisabled={!done && (!current || !next || next !== repeat || problem !== null)}
      onConfirm={confirm}
      onClose={() => !busy && onClose()}
    >
      {done ? (
        <FormMessage tone="success">Your password was changed. Use the new one next time you sign in.</FormMessage>
      ) : (
        <div className="grid gap-3">
          <Input
            id="current-password"
            label="Current password"
            type="password"
            autoComplete="current-password"
            value={current}
            onChange={(event) => setCurrent(event.target.value)}
          />
          <Input
            id="new-password"
            label="New password"
            type="password"
            autoComplete="new-password"
            hint="At least 8 characters, with a letter and a number."
            value={next}
            onChange={(event) => setNext(event.target.value)}
          />
          <Input
            id="repeat-password"
            label="Repeat new password"
            type="password"
            autoComplete="new-password"
            value={repeat}
            onChange={(event) => setRepeat(event.target.value)}
            error={problem ?? undefined}
          />
          {error && <FormMessage tone="danger">{error}</FormMessage>}
        </div>
      )}
    </Dialog>
  );
}
