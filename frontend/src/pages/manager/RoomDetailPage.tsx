import { useCallback, useState } from "react";
import { Link, useParams } from "react-router-dom";

import PageHeader from "../../components/layout/PageHeader";
import ApproveDialog from "../../components/manager/ApproveDialog";
import GroupCategories from "../../components/manager/GroupCategories";
import { GROUP_STATUS, ROOM_STATUS, groupEditPath } from "../../components/manager/labels";
import { RedFlagBadges } from "../../components/manager/RedFlagList";
import { Button, ButtonLink, Card, ErrorState, FormMessage, Icon, LoadingState, Pill, StatCard } from "../../components/ui";
import { ROUTES } from "../../config/routes";
import { useApi } from "../../hooks/useApi";
import { usePageTitle } from "../../hooks/usePageTitle";
import { api } from "../../services/api";
import type { ManagerGroup } from "../../types/api";
import { ROOM_TYPE_LABELS, formatDate } from "../../utils/studentProgress";
import { groupPath } from "./RoomsPage";

function GroupBlock({ group, onApprove }: { group: ManagerGroup; onApprove?: () => void }) {
  return (
    <li className="rounded-card bg-surface-sunken p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-semibold">{group.result.members.map((member) => member.full_name).join(", ")}</p>
          <p className="mt-0.5 text-sm text-muted">
            Group #{group.id} · <Pill tone={GROUP_STATUS[group.status].tone}>{GROUP_STATUS[group.status].label}</Pill>
            {group.modified_at && <> · changed by {group.modified_by ?? "a manager"}</>}
          </p>
        </div>
        <RedFlagBadges counts={group.red_flag_counts} />
      </div>
      <div className="mt-3">
        <GroupCategories compact overall={group.result.room_score} level={group.result.compatibility_level} categories={group.categories} />
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <ButtonLink to={groupPath(group.id)} variant="secondary" size="sm">
          Details and red flags
        </ButtonLink>
        {onApprove && (
          <>
            <ButtonLink to={groupEditPath(group.id)} variant="outline" size="sm">
              <Icon name="edit" size={16} />
              Change group
            </ButtonLink>
            <Button size="sm" onClick={onApprove}>
              <Icon name="check" size={16} />
              Approve into this room
            </Button>
          </>
        )}
      </div>
    </li>
  );
}

export default function RoomDetailPage() {
  const roomId = Number(useParams().roomId);
  const load = useCallback((signal: AbortSignal) => api.manager.room(roomId, signal), [roomId]);
  const { data, error, loading, reload } = useApi(load);
  const [approving, setApproving] = useState<ManagerGroup | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  usePageTitle(data ? `Room ${data.number}` : "Room");

  if (loading && !data) return <LoadingState label="Loading the room…" />;
  if (error || !data) return <ErrorState error={error} onRetry={reload} title="Could not load this room" />;

  return (
    <>
      <ButtonLink to={ROUTES.manager.roomList} variant="outline" size="sm" className="mb-4">
        <Icon name="arrowLeft" size={16} />
        All rooms
      </ButtonLink>
      <PageHeader
        eyebrow={`${data.building}${data.floor !== null ? ` · floor ${data.floor}` : ""}`}
        title={`Room ${data.number}`}
        actions={<Pill tone={ROOM_STATUS[data.status].tone}>{ROOM_STATUS[data.status].label}</Pill>}
      />
      {message && (
        <div className="mb-4">
          <FormMessage tone="success">{message}</FormMessage>
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Room type" value={ROOM_TYPE_LABELS[data.room_type]} />
        <StatCard label="Capacity" value={data.capacity} size="lg" />
        <StatCard label="Occupants" value={data.occupants_count} tone="accent" size="lg" />
        <StatCard label="Free places" value={data.available_places} tone="success" size="lg" />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card title="Current occupants">
          {data.occupants.length === 0 ? (
            <p className="text-sm text-muted">Nobody lives here yet.</p>
          ) : (
            <ul className="divide-y divide-border">
              {data.occupants.map((person) => (
                <li key={person.id} className="flex justify-between gap-3 py-2.5 first:pt-0 last:pb-0">
                  <span>
                    <b>{person.full_name}</b>
                    <span className="block text-xs text-muted">{person.email}</span>
                  </span>
                  <span className="text-right text-xs text-muted">
                    since {formatDate(person.assigned_at)}
                    {person.group_id === null ? (
                      <span className="block font-semibold">Single room</span>
                    ) : (
                      <Link to={groupPath(person.group_id)} className="block font-semibold text-accent hover:underline">
                        Group #{person.group_id}
                      </Link>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Approved group in this room">
          {data.groups.length === 0 ? (
            <p className="text-sm text-muted">No approved group has been placed here.</p>
          ) : (
            <ul className="flex flex-col gap-3">
              {data.groups.map((group) => (
                <GroupBlock key={group.id} group={group} />
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card
        className="mt-6"
        title="Recommended groups that fit"
        description={`Proposed ${ROOM_TYPE_LABELS[data.room_type].toLowerCase()} groups that fit into the ${data.available_places} free ${
          data.available_places === 1 ? "place" : "places"
        }, best room score first. Nothing is assigned until you approve.`}
      >
        {data.suggested_groups.length === 0 ? (
          <p className="text-sm text-muted">
            {data.available_places === 0 ? "The room is full." : "No proposed group fits. Run matching on the Room groups page."}
          </p>
        ) : (
          <ul className="flex flex-col gap-3">
            {data.suggested_groups.map((group) => (
              <GroupBlock key={group.id} group={group} onApprove={() => setApproving(group)} />
            ))}
          </ul>
        )}
      </Card>

      <ApproveDialog
        group={approving}
        initialRoomId={data.id}
        onClose={() => setApproving(null)}
        onDone={(result) => {
          setApproving(null);
          setMessage(`Approved: ${result.result.members.map((m) => m.full_name).join(", ")} now live in room ${data.number}.`);
          reload();
        }}
      />
    </>
  );
}
