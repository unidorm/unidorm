import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { RELOCATION_STATUS, roomLabel, textareaClass } from "../../components/feedback/labels";
import { EmptyBox } from "../../components/illustrations/Illustrations";
import PageHeader from "../../components/layout/PageHeader";
import { Button, Card, Dialog, ErrorState, FormMessage, LoadingState, Pill, Select } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import { errorMessage } from "../../services/apiClient";
import type { ManagerRelocation, RelocationStatus } from "../../types/api";
import { formatDate } from "../../utils/studentProgress";
import { groupPath } from "./RoomsPage";

const FILTERS: Array<{ value: RelocationStatus | ""; label: string }> = [
  { value: "pending", label: "Pending" },
  { value: "", label: "All" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "cancelled", label: "Cancelled" },
];

type Decision = { request: ManagerRelocation; decision: "approved" | "rejected" };

/** Phase 6: students' requests to move to another room; the Housing Office approves or rejects them. */
export default function RelocationsPage() {
  const [status, setStatus] = useState<RelocationStatus | "">("pending");
  const load = useCallback((signal: AbortSignal) => api.manager.relocations(status || undefined, signal), [status]);
  const { data, error, loading, reload } = useApi(load);
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    reload();
  }, [status, reload]);

  const [deciding, setDeciding] = useState<Decision | null>(null);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const openDecision = (request: ManagerRelocation, decision: Decision["decision"]) => {
    setComment("");
    setActionError(null);
    setDeciding({ request, decision });
  };

  const confirm = async () => {
    if (!deciding) return;
    setBusy(true);
    setActionError(null);
    try {
      await api.manager.decideRelocation(deciding.request.id, deciding.decision, comment.trim());
      setDeciding(null);
      reload();
    } catch (reason) {
      setActionError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const rejecting = deciding?.decision === "rejected";

  return (
    <>
      <PageHeader
        eyebrow="Housing Office · Jastar City"
        title="Relocation requests"
        description="Requests from students who want to move to another room. Approving records your decision; you then move the student with Change group on the room group page."
      />
      <Card
        title="Requests"
        actions={
          <Select
            label="Status"
            value={status}
            className="w-48"
            onChange={(event) => setStatus(event.target.value as RelocationStatus | "")}
          >
            {FILTERS.map((filter) => (
              <option key={filter.value} value={filter.value}>
                {filter.label}
              </option>
            ))}
          </Select>
        }
      >
        {loading && !data ? (
          <LoadingState label="Loading requests…" />
        ) : error || !data ? (
          <ErrorState error={error} onRetry={reload} title="Could not load the relocation requests" />
        ) : data.length === 0 ? (
          <div className="flex flex-col items-center py-8 text-center">
            <EmptyBox className="w-32" />
            <p className="mt-4 text-sm text-muted">
              {status === "pending" ? "No pending requests. Students send them from the My room page." : "No requests here."}
            </p>
          </div>
        ) : (
          <ul className="grid gap-4">
            {data.map((request) => (
              <li key={request.id} className="rounded-card bg-surface-sunken p-5 text-sm">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="font-display text-base font-semibold">{request.student_name}</p>
                    <p className="text-muted">{request.student_email}</p>
                  </div>
                  <Pill tone={RELOCATION_STATUS[request.status].tone}>{RELOCATION_STATUS[request.status].label}</Pill>
                </div>
                <dl className="mt-3 grid gap-x-6 gap-y-1 sm:grid-cols-[auto_1fr]">
                  <dt className="text-muted">Reason</dt>
                  <dd className="font-semibold">{request.reason_label}</dd>
                  <dt className="text-muted">Details</dt>
                  <dd>{request.details}</dd>
                  {request.preferred && (
                    <>
                      <dt className="text-muted">Preferred</dt>
                      <dd>{request.preferred}</dd>
                    </>
                  )}
                  <dt className="text-muted">Room when asked</dt>
                  <dd>{roomLabel(request.room)}</dd>
                  <dt className="text-muted">Room now</dt>
                  <dd>{roomLabel(request.current_room)}</dd>
                  <dt className="text-muted">Sent</dt>
                  <dd>{formatDate(request.created_at)}</dd>
                  {request.decided_at && request.status !== "pending" && (
                    <>
                      <dt className="text-muted">{request.status === "cancelled" ? "Cancelled" : "Decided"}</dt>
                      <dd>
                        {formatDate(request.decided_at)}
                        {request.decided_by && ` by ${request.decided_by}`}
                      </dd>
                    </>
                  )}
                  {request.manager_comment && (
                    <>
                      <dt className="text-muted">Your comment</dt>
                      <dd>{request.manager_comment}</dd>
                    </>
                  )}
                </dl>
                <div className="mt-4 flex flex-wrap items-center gap-3">
                  {request.status === "pending" && (
                    <>
                      <Button size="sm" onClick={() => openDecision(request, "approved")}>
                        Approve
                      </Button>
                      <Button size="sm" variant="secondary" onClick={() => openDecision(request, "rejected")}>
                        Reject
                      </Button>
                    </>
                  )}
                  {request.group_id && (
                    <Link to={groupPath(request.group_id)} className="font-semibold text-accent hover:underline">
                      Open room group
                    </Link>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Dialog
        open={deciding !== null}
        title={rejecting ? "Reject the request?" : "Approve the request?"}
        confirmLabel={rejecting ? "Reject" : "Approve"}
        danger={rejecting}
        busy={busy}
        confirmDisabled={rejecting && comment.trim() === ""}
        onConfirm={confirm}
        onClose={() => !busy && setDeciding(null)}
      >
        {deciding && (
          <div className="grid gap-3 text-sm">
            <p>
              {rejecting
                ? `Tell ${deciding.request.student_name} why. The student sees this comment.`
                : `${deciding.request.student_name} sees that the request is approved. Approving does not move the student: do it with Change group on the room group page.`}
            </p>
            <label className="font-medium text-muted" htmlFor="relocation-comment">
              Comment for the student {rejecting ? "(required)" : "(optional)"}
            </label>
            <textarea
              id="relocation-comment"
              className={textareaClass}
              maxLength={1000}
              value={comment}
              onChange={(event) => setComment(event.target.value)}
            />
            {actionError && <FormMessage tone="danger">{actionError}</FormMessage>}
          </div>
        )}
      </Dialog>
    </>
  );
}
