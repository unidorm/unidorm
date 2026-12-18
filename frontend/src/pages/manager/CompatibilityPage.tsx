import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import PageHeader from "../../components/layout/PageHeader";
import { GROUP_STATUS } from "../../components/manager/labels";
import RedFlagList, { RedFlagBadges } from "../../components/manager/RedFlagList";
import { LEVEL_TONE } from "../../components/matching/levels";
import { Card, ErrorState, LoadingState, Pill, Select } from "../../components/ui";
import { usePageTitle } from "../../hooks/usePageTitle";
import { api } from "../../services/api";
import type { GroupRedFlag, GroupStatus, ManagerGroup, Severity } from "../../types/api";
import { ROOM_TYPE_LABELS } from "../../utils/studentProgress";
import { groupPath } from "./RoomsPage";

const CATEGORIES = ["sleep", "noise", "cleanliness", "visitors", "study"] as const;

/** Results of the Phase 3 matching for every group, and the red flags found in them. */
export default function CompatibilityPage() {
  usePageTitle("Compatibility");
  const [status, setStatus] = useState<GroupStatus | "">("proposed");
  const [severity, setSeverity] = useState<Severity | "">("");
  const [groups, setGroups] = useState<ManagerGroup[] | null>(null);
  const [flags, setFlags] = useState<GroupRedFlag[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setGroups(null);
    setFlags(null);
    setError(null);
    const filter = status || undefined;
    Promise.all([
      api.manager.groups(filter, controller.signal),
      api.manager.redFlags({ status: filter, severity: severity || undefined }, controller.signal),
    ])
      .then(([groupRows, flagRows]) => {
        if (controller.signal.aborted) return;
        setGroups(groupRows);
        setFlags(flagRows);
      })
      .catch((reason) => !controller.signal.aborted && setError(reason));
    return () => controller.abort();
  }, [status, severity, version]);

  return (
    <>
      <PageHeader
        eyebrow="Housing Office · Matching results"
        title="Compatibility"
        description="Scores from the matching system for each recommended group, by category, with the conflicts found in the students' answers."
      />
      <div className="mb-4 flex flex-wrap gap-3">
        <Select label="Groups" value={status} onChange={(event) => setStatus(event.target.value as GroupStatus | "")} className="w-56">
          <option value="proposed">Waiting for review</option>
          <option value="approved">Approved</option>
          <option value="">Proposed and approved</option>
        </Select>
        <Select label="Red flags" value={severity} onChange={(event) => setSeverity(event.target.value as Severity | "")} className="w-48">
          <option value="">All severities</option>
          <option value="high">High only</option>
          <option value="medium">Medium only</option>
        </Select>
      </div>

      {error ? (
        <ErrorState error={error} onRetry={() => setVersion((v) => v + 1)} title="Could not load matching results" />
      ) : groups === null || flags === null ? (
        <LoadingState label="Loading matching results…" />
      ) : (
        <>
          <Card title="Recommended groups" description="High 80–100 · Medium 60–79 · Low 0–59.">
            {groups.length === 0 ? (
              <p className="text-sm text-muted">No groups. Run matching on the Room groups page.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[60rem] text-left text-sm">
                  <thead>
                    <tr className="border-b border-border text-xs text-muted">
                      <th className="py-2 font-semibold">Group</th>
                      <th className="py-2 font-semibold">Overall</th>
                      {groups[0].categories.map((item) => (
                        <th key={item.category} className="py-2 font-semibold">
                          {item.title}
                        </th>
                      ))}
                      <th className="py-2 font-semibold">Red flags</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {groups.map((group) => {
                      const byCategory = Object.fromEntries(group.categories.map((item) => [item.category, item]));
                      return (
                        <tr key={group.id} className="align-top">
                          <td className="py-2.5 pr-3">
                            <Link to={groupPath(group.id)} className="font-semibold hover:underline">
                              {group.result.members.map((member) => member.full_name).join(", ")}
                            </Link>
                            <span className="block text-xs text-muted">
                              {ROOM_TYPE_LABELS[group.room_type]} · {GROUP_STATUS[group.status].label}
                            </span>
                          </td>
                          <td className="py-2.5">
                            <Pill tone={LEVEL_TONE[group.result.compatibility_level]}>
                              {group.result.room_score}% {group.result.compatibility_level}
                            </Pill>
                          </td>
                          {CATEGORIES.map((key) => {
                            const item = byCategory[key];
                            return (
                              <td key={key} className="py-2.5">
                                {item && <Pill tone={LEVEL_TONE[item.level]}>{item.score}% {item.level}</Pill>}
                              </td>
                            );
                          })}
                          <td className="py-2.5">
                            <RedFlagBadges counts={group.red_flag_counts} />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card
            className="mt-6"
            title="Red flags"
            description="A red flag is a scoring rule below 60% for a pair (high below 30%), shown with both students' answers."
          >
            {flags.length === 0 ? (
              <RedFlagList flags={[]} />
            ) : (
              <div className="flex flex-col gap-6">
                {[...new Set(flags.map((flag) => flag.group_id))].map((groupId) => {
                  const group = groups.find((item) => item.id === groupId);
                  return (
                    <section key={groupId}>
                      <h3 className="mb-2 font-semibold">
                        <Link to={groupPath(groupId)} className="hover:underline">
                          {group ? group.result.members.map((member) => member.full_name).join(", ") : `Group #${groupId}`}
                        </Link>
                      </h3>
                      <RedFlagList flags={flags.filter((flag) => flag.group_id === groupId)} />
                    </section>
                  );
                })}
              </div>
            )}
          </Card>
        </>
      )}
    </>
  );
}
