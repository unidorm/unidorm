import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import { errorMessage } from "../../services/apiClient";
import type { GroupAgreement } from "../../types/api";
import { formatDate } from "../../utils/studentProgress";
import { AGREEMENT_STATUS, agreementPath } from "../agreement/labels";
import SigningProgress from "../agreement/SigningProgress";
import { Button, Card, Dialog, ErrorState, FormMessage, LoadingState, Pill } from "../ui";

/** Phase 5 on the manager's group page: the group's roommate agreement and withdrawing an approval. */
export default function GroupAgreementCard({
  groupId,
  groupStatus,
  names,
  onChanged,
}: {
  groupId: number;
  groupStatus: string;
  names: string;
  onChanged: () => void;
}) {
  const load = useCallback((signal: AbortSignal) => api.manager.groupAgreement(groupId, signal), [groupId]);
  const { data, error, loading, reload, setData } = useApi(load);
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "danger"; text: string } | null>(null);

  // Load again when the group is approved or rejected on the same page.
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    reload();
  }, [groupStatus, reload]);

  if (groupStatus === "proposed") return null;
  if (loading && !data) return <LoadingState label="Loading the roommate agreement…" className="py-6" />;
  if (error || !data) return <ErrorState error={error} onRetry={reload} title="Could not load the roommate agreement" />;

  const run = async (action: () => Promise<GroupAgreement>, success: string) => {
    setBusy(true);
    setMessage(null);
    try {
      setData(await action());
      setMessage({ tone: "success", text: success });
      setConfirming(false);
      onChanged();
    } catch (reason) {
      setMessage({ tone: "danger", text: errorMessage(reason) });
      setConfirming(false);
    } finally {
      setBusy(false);
    }
  };

  const agreement = data.agreement;
  return (
    <Card
      className="mb-6"
      title="Roommate agreement"
      description="Created when the group is approved. The students review, edit and sign it; you can follow the progress."
      actions={agreement ? <Pill tone={AGREEMENT_STATUS[agreement.status].tone}>{AGREEMENT_STATUS[agreement.status].label}</Pill> : undefined}
    >
      {message && (
        <div className="mb-4">
          <FormMessage tone={message.tone}>{message.text}</FormMessage>
        </div>
      )}
      {agreement ? (
        <div className="flex flex-col gap-4">
          <p className="text-sm text-muted">
            Version {agreement.version} · created {formatDate(agreement.created_at)}
            {agreement.fully_signed_at ? ` · fully signed ${formatDate(agreement.fully_signed_at)}` : ""}.{" "}
            <Link to={agreementPath(agreement.id)} className="font-semibold text-accent hover:underline">
              Open agreement
            </Link>
          </p>
          <SigningProgress signing={agreement.signing} />
        </div>
      ) : data.group_status === "approved" ? (
        <div className="flex flex-wrap items-center gap-3">
          <p className="min-w-0 flex-1 text-sm text-muted">
            This group was approved before roommate agreements existed, so it has none yet.
          </p>
          <Button loading={busy} onClick={() => run(() => api.manager.createAgreement(groupId), "The agreement was created.")}>
            Create agreement
          </Button>
        </div>
      ) : (
        <p className="text-sm text-muted">This group is not approved, so it has no active agreement.</p>
      )}

      {data.history.length > 0 && (
        <div className="mt-4 text-sm">
          <p className="font-semibold">Cancelled agreements</p>
          <ul className="mt-1 flex flex-col gap-1 text-muted">
            {data.history.map((old) => (
              <li key={old.id}>
                <Link to={agreementPath(old.id)} className="font-semibold text-accent hover:underline">
                  #{old.id}
                </Link>{" "}
                · v{old.version} · {old.signed}/{old.required} signed · cancelled {formatDate(old.cancelled_at)}
                {old.cancel_reason ? ` — ${old.cancel_reason}` : ""}
              </li>
            ))}
          </ul>
        </div>
      )}

      {data.group_status === "approved" && (
        <div className="mt-5 border-t border-border pt-4">
          <Button variant="outline" onClick={() => setConfirming(true)}>
            Withdraw approval
          </Button>
        </div>
      )}

      <Dialog
        open={confirming}
        title="Withdraw the approval of this group?"
        confirmLabel="Withdraw approval"
        danger
        busy={busy}
        onConfirm={() =>
          run(
            () => api.manager.revokeGroup(groupId),
            "Approval withdrawn. The students left the room and their agreement was cancelled. They are matched again in the next run.",
          )
        }
        onClose={() => setConfirming(false)}
      >
        <p>
          {names} will leave their room and go back to the matching pool. Their roommate agreement is cancelled, including
          any signatures; it stays visible here for the record. A new group they join gets a new agreement.
        </p>
      </Dialog>
    </Card>
  );
}
