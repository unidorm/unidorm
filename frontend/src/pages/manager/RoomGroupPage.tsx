import { useCallback, useState } from "react";
import { Link, useParams } from "react-router-dom";

import PageHeader from "../../components/layout/PageHeader";
import ApproveDialog from "../../components/manager/ApproveDialog";
import GroupAgreementCard from "../../components/manager/GroupAgreementCard";
import GroupCategories from "../../components/manager/GroupCategories";
import { GROUP_STATUS, groupEditPath, roomName, roomPath } from "../../components/manager/labels";
import RedFlagList, { RedFlagBadges } from "../../components/manager/RedFlagList";
import GroupDetailView from "../../components/matching/GroupDetailView";
import { Button, ButtonLink, Card, Dialog, ErrorState, FormMessage, Icon, LoadingState, Pill } from "../../components/ui";
import { ROUTES } from "../../config/routes";
import { useApi } from "../../hooks/useApi";
import { usePageTitle } from "../../hooks/usePageTitle";
import { api } from "../../services/api";
import { errorMessage } from "../../services/apiClient";
import { ROOM_TYPE_LABELS, formatDate } from "../../utils/studentProgress";

export default function RoomGroupPage() {
  usePageTitle("Room group");
  const groupId = Number(useParams().groupId);
  const load = useCallback((signal: AbortSignal) => api.manager.group(groupId, signal), [groupId]);
  const { data, error, loading, reload, setData } = useApi(load);
  const [dialog, setDialog] = useState<"approve" | "assign" | "reject" | "cancel" | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "danger"; text: string } | null>(null);

  if (loading && !data) return <LoadingState label="Loading the room group…" />;
  if (error || !data) return <ErrorState error={error} onRetry={reload} title="Could not load this room group" />;

  const reject = async () => {
    setBusy(true);
    setMessage(null);
    try {
      await api.matching.reject(data.id);
      setMessage({ tone: "success", text: "Rejected. These students will be matched again in the next run." });
      setDialog(null);
      reload();
    } catch (reason) {
      setMessage({ tone: "danger", text: errorMessage(reason) });
      setDialog(null);
    } finally {
      setBusy(false);
    }
  };

  const cancelApproval = async () => {
    setBusy(true);
    setMessage(null);
    try {
      await api.manager.revokeGroup(data.id);
      setMessage({
        tone: "success",
        text: "Approval cancelled. The room is free again; the students can get another room type and are matched again in the next run.",
      });
      reload();
    } catch (reason) {
      setMessage({ tone: "danger", text: errorMessage(reason) });
    } finally {
      setDialog(null);
      setBusy(false);
    }
  };

  const names = data.result.members.map((member) => member.full_name).join(", ");

  return (
    <>
      <ButtonLink to={ROUTES.manager.rooms} variant="outline" size="sm" className="mb-4">
        <Icon name="arrowLeft" size={16} />
        All room groups
      </ButtonLink>
      <PageHeader
        eyebrow={`${ROOM_TYPE_LABELS[data.room_type]} · group #${data.id} · proposed ${formatDate(data.created_at)}`}
        title={names}
        actions={<Pill tone={GROUP_STATUS[data.status].tone}>{GROUP_STATUS[data.status].label}</Pill>}
      />
      {message && (
        <div className="mb-6">
          <FormMessage tone={message.tone}>{message.text}</FormMessage>
        </div>
      )}

      {data.status === "proposed" && (
        <div className="mb-6 flex flex-wrap items-center gap-3 rounded-card bg-surface p-4">
          <p className="min-w-0 flex-1 basis-64 text-sm text-muted">
            This is a recommendation. Check the scores and red flags, change the members if needed, then approve to place
            the students in a room.
            {data.modified_at && (
              <>
                {" "}
                Changed by {data.modified_by ?? "a manager"} on {formatDate(data.modified_at)}.
              </>
            )}
          </p>
          <ButtonLink to={groupEditPath(data.id)} variant="secondary">
            <Icon name="edit" size={18} />
            Change group
          </ButtonLink>
          <Button onClick={() => setDialog("approve")}>
            <Icon name="check" size={18} />
            Approve and assign room
          </Button>
          <Button variant="outline" onClick={() => setDialog("reject")}>
            Reject
          </Button>
        </div>
      )}
      {data.status !== "proposed" && (
        <div className="mb-6 flex flex-wrap items-center gap-3 rounded-card bg-surface p-4 text-sm">
          <p className="min-w-0 flex-1 basis-64 text-muted">
            {GROUP_STATUS[data.status].label}
            {data.decided_at ? ` on ${formatDate(data.decided_at)}` : ""}
            {data.decided_by ? ` by ${data.decided_by}` : ""}.
            {data.status === "approved" &&
              (data.room ? (
                <>
                  {" "}
                  Room:{" "}
                  <Link to={roomPath(data.room.id)} className="font-semibold text-accent hover:underline">
                    {roomName(data.room)}
                  </Link>
                  .
                </>
              ) : (
                " No room has been assigned yet."
              ))}
          </p>
          {data.status === "approved" && !data.room && (
            <Button onClick={() => setDialog("assign")}>
              <Icon name="door" size={18} />
              Assign room
            </Button>
          )}
          {data.status === "approved" && (
            <Button variant="outline" onClick={() => setDialog("cancel")}>
              Cancel approval
            </Button>
          )}
        </div>
      )}

      <GroupAgreementCard groupId={data.id} groupStatus={data.status} names={names} onChanged={reload} />

      <div className="mb-6 grid gap-6 lg:grid-cols-2">
        <Card title="Compatibility by category">
          <GroupCategories overall={data.result.room_score} level={data.result.compatibility_level} categories={data.categories} />
        </Card>
        <Card title="Red flags" actions={<RedFlagBadges counts={data.red_flag_counts} />}>
          <RedFlagList flags={data.red_flags} showPair={data.result.members.length > 2} />
        </Card>
      </div>

      <GroupDetailView detail={{ ...data.result, pairs: data.pairs }} />

      <ApproveDialog
        group={dialog === "approve" || dialog === "assign" ? data : null}
        mode={dialog === "assign" ? "assign" : "approve"}
        onClose={() => setDialog(null)}
        onDone={(result) => {
          setDialog(null);
          setData(result);
          setMessage({
            tone: "success",
            text: `Approved and placed in ${result.room ? roomName(result.room) : "the room"}. The students can now see their room and roommates, and their roommate agreement was created.`,
          });
        }}
      />
      <Dialog
        open={dialog === "reject"}
        title="Reject this group?"
        confirmLabel="Reject group"
        danger
        busy={busy}
        onConfirm={reject}
        onClose={() => setDialog(null)}
      >
        <p>
          {names} will not be placed together. They go back to the pool and are matched again in the next run.
        </p>
      </Dialog>
      <Dialog
        open={dialog === "cancel"}
        title="Cancel this approval?"
        confirmLabel="Cancel approval"
        danger
        busy={busy}
        onConfirm={cancelApproval}
        onClose={() => setDialog(null)}
      >
        <p>
          {names} leave {data.room ? roomName(data.room) : "their room"} and go back to the matching pool. Their roommate
          agreement is cancelled. You can then change their room type on the Students page, run matching again or make a
          group by hand.
        </p>
      </Dialog>
    </>
  );
}
