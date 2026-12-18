import { useCallback } from "react";
import { Link } from "react-router-dom";

import PageHeader from "../../components/layout/PageHeader";
import { RedFlagBadges } from "../../components/manager/RedFlagList";
import { LEVEL_TONE } from "../../components/matching/levels";
import { ButtonLink, Card, ErrorState, LoadingState, Pill, ProgressBar, StatCard } from "../../components/ui";
import { ROUTES } from "../../config/routes";
import { useApi } from "../../hooks/useApi";
import { usePageTitle } from "../../hooks/usePageTitle";
import { api } from "../../services/api";
import { ROOM_TYPE_LABELS } from "../../utils/studentProgress";
import { groupPath } from "./RoomsPage";

/** Housing Office overview. Every number comes from GET /api/manager/dashboard. */
export default function DashboardPage() {
  usePageTitle("Dashboard");
  const stats = useApi(api.manager.dashboard);
  const loadPending = useCallback((signal: AbortSignal) => api.manager.groups("proposed", signal), []);
  const pending = useApi(loadPending);

  if (stats.loading && !stats.data) return <LoadingState label="Loading the dashboard…" />;
  if (stats.error || !stats.data) return <ErrorState error={stats.error} onRetry={stats.reload} title="Could not load the dashboard" />;
  const s = stats.data;

  return (
    <>
      <PageHeader
        eyebrow="Housing Office · Jastar City"
        title="Dashboard"
        description="The algorithm recommends room groups. You review them and make the final decision."
        actions={<ButtonLink to={ROUTES.manager.rooms}>Review room groups</ButtonLink>}
      />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3 xl:grid-cols-6">
        <StatCard label="Rooms" value={s.total_rooms} size="lg" />
        <StatCard label="Students" value={s.total_students} size="lg" />
        <StatCard label="Occupied rooms" value={s.occupied_rooms} tone="accent" size="lg" />
        <StatCard label="Available places" value={s.available_places} tone="success" size="lg" />
        <StatCard label="Groups awaiting approval" value={s.pending_groups} tone="warning" size="lg" />
        <StatCard label="Approved groups" value={s.approved_groups} tone="success" size="lg" />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="Placement" description="From the rooms and room assignments in the database.">
          <div className="flex flex-col gap-4">
            <ProgressBar
              label="Places taken"
              valueLabel={`${s.total_capacity - s.available_places} of ${s.total_capacity}`}
              value={s.total_capacity - s.available_places}
              max={Math.max(s.total_capacity, 1)}
            />
            <ProgressBar
              label="Questionnaires submitted"
              valueLabel={`${s.questionnaires_submitted} of ${s.total_students} students`}
              value={s.questionnaires_submitted}
              max={Math.max(s.total_students, 1)}
              tone="success"
            />
            <ul className="grid grid-cols-2 gap-3 text-sm">
              <li className="rounded-control bg-surface-sunken p-3">
                <b className="block text-lg tabular-nums">{s.assigned_students}</b>
                <span className="text-muted">students placed in a room</span>
              </li>
              <li className="rounded-control bg-surface-sunken p-3">
                <b className="block text-lg tabular-nums">{s.students_without_group}</b>
                <span className="text-muted">ready to match, no group yet</span>
              </li>
              <li className="rounded-control bg-surface-sunken p-3">
                <b className="block text-lg tabular-nums">{s.full_rooms}</b>
                <span className="text-muted">full rooms</span>
              </li>
              <li className="rounded-control bg-surface-sunken p-3">
                <b className={s.approved_without_room ? "block text-lg tabular-nums text-warning" : "block text-lg tabular-nums"}>
                  {s.approved_without_room}
                </b>
                <span className="text-muted">approved groups without a room</span>
              </li>
            </ul>
            {s.total_rooms === 0 && (
              <p className="text-sm text-muted">
                No rooms yet. <Link to={ROUTES.manager.roomList} className="font-semibold text-accent hover:underline">Add rooms</Link> so
                approved groups can be placed.
              </p>
            )}
          </div>
        </Card>

        <Card
          title="Waiting for your review"
          description={
            s.pending_groups_with_high_flags > 0
              ? `${s.pending_groups_with_high_flags} of ${s.pending_groups} proposed groups have high-severity red flags.`
              : "Proposed groups, lowest room score first."
          }
        >
          {pending.loading && !pending.data ? (
            <LoadingState label="Loading groups…" className="py-6" />
          ) : pending.error || !pending.data ? (
            <ErrorState error={pending.error} onRetry={pending.reload} title="Could not load groups" />
          ) : pending.data.length === 0 ? (
            <p className="text-sm text-muted">Nothing to review. Run matching on the Room groups page.</p>
          ) : (
            <ul className="divide-y divide-border">
              {[...pending.data]
                .sort((a, b) => a.result.room_score - b.result.room_score)
                .map((group) => (
                  <li key={group.id} className="flex items-center justify-between gap-4 py-3 first:pt-0 last:pb-0">
                    <Link to={groupPath(group.id)} className="min-w-0 hover:underline">
                      <p className="truncate text-sm font-semibold">
                        {group.result.members.map((member) => member.full_name).join(", ")}
                      </p>
                      <p className="mt-0.5 text-sm text-muted">{ROOM_TYPE_LABELS[group.room_type]}</p>
                    </Link>
                    <div className="flex shrink-0 items-center gap-2">
                      <RedFlagBadges counts={group.red_flag_counts} />
                      <Pill tone={LEVEL_TONE[group.result.compatibility_level]}>{group.result.room_score}%</Pill>
                    </div>
                  </li>
                ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
