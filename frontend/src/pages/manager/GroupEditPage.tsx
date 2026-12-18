import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import PageHeader from "../../components/layout/PageHeader";
import GroupCategories from "../../components/manager/GroupCategories";
import RedFlagList, { RedFlagBadges } from "../../components/manager/RedFlagList";
import { Button, ButtonLink, Card, Dialog, ErrorState, FormMessage, Icon, LoadingState, Select } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { usePageTitle } from "../../hooks/usePageTitle";
import { api } from "../../services/api";
import { errorMessage } from "../../services/apiClient";
import type { GroupPreview, ManagerGroupDetail, ManagerStudent, StudentRef } from "../../types/api";
import { ROOM_TYPE_LABELS } from "../../utils/studentProgress";
import { groupPath } from "./RoomsPage";

const CAPACITY = { single: 1, double: 2, triple: 3, quad: 4 } as const;

/**
 * Change who is in a proposed group. Every change is scored by the backend (Phase 3 algorithm) before
 * saving, and saving keeps the group proposed: approving is a separate, explicit step.
 */
function Editor({ group }: { group: ManagerGroupDetail }) {
  const navigate = useNavigate();
  const [members, setMembers] = useState<StudentRef[]>(group.result.members);
  const [candidates, setCandidates] = useState<ManagerStudent[] | null>(null);
  const [anyType, setAnyType] = useState(false);
  const [toAdd, setToAdd] = useState<number | "">("");
  const [preview, setPreview] = useState<GroupPreview | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const capacity = CAPACITY[group.room_type];
  const ids = members.map((member) => member.id);
  const idsKey = ids.join(",");
  const original = group.result.members.map((member) => member.id).sort().join(",");
  const changed = [...ids].sort().join(",") !== original;

  useEffect(() => {
    const controller = new AbortController();
    api.manager
      .students({ status: "waiting", room_type: anyType ? "" : group.room_type }, controller.signal)
      .then((rows) => !controller.signal.aborted && setCandidates(rows))
      .catch((reason) => !controller.signal.aborted && setPreviewError(errorMessage(reason)));
    return () => controller.abort();
  }, [anyType, group.room_type]);

  useEffect(() => {
    const current = idsKey ? idsKey.split(",").map(Number) : [];
    setPreview(null);
    setPreviewError(null);
    if (current.length < 2) return;
    let cancelled = false;
    setPreviewing(true);
    api.manager
      .preview(current, group.id)
      .then((result) => !cancelled && setPreview(result))
      .catch((reason) => !cancelled && setPreviewError(errorMessage(reason)))
      .finally(() => !cancelled && setPreviewing(false));
    return () => {
      cancelled = true;
    };
  }, [idsKey, group.id]);

  const available = (candidates ?? []).filter((student) => !ids.includes(student.id));
  const add = () => {
    const student = available.find((item) => item.id === toAdd);
    if (!student) return;
    setMembers([...members, { id: student.id, full_name: student.full_name }]);
    setToAdd("");
  };
  const removed = group.result.members.filter((member) => !ids.includes(member.id));
  const added = members.filter((member) => !group.result.members.some((item) => item.id === member.id));

  const save = async () => {
    setSaving(true);
    setSaveError(null);
    try {
      await api.manager.updateMembers(group.id, ids);
      navigate(groupPath(group.id), { replace: true });
    } catch (reason) {
      setSaveError(errorMessage(reason));
      setConfirming(false);
    } finally {
      setSaving(false);
    }
  };

  const canSave = changed && members.length >= 2 && preview !== null && preview.errors.length === 0 && !previewing;

  return (
    <>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
        <Card title="Members" description={`${members.length} of ${capacity} places · ${ROOM_TYPE_LABELS[group.room_type]}`}>
          <ul className="flex flex-col gap-2">
            {members.map((member) => (
              <li key={member.id} className="flex items-center justify-between gap-3 rounded-control bg-surface-sunken px-3 py-2">
                <span className="font-semibold">{member.full_name}</span>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setMembers(members.filter((item) => item.id !== member.id))}
                  aria-label={`Remove ${member.full_name}`}
                >
                  <Icon name="close" size={16} />
                  Remove
                </Button>
              </li>
            ))}
          </ul>
          <div className="mt-4 flex flex-col gap-2">
            <Select
              label="Add a student without a group"
              value={toAdd}
              onChange={(event) => setToAdd(event.target.value ? Number(event.target.value) : "")}
              disabled={members.length >= capacity || candidates === null}
            >
              <option value="">{candidates === null ? "Loading…" : available.length ? "Choose a student" : "Nobody available"}</option>
              {available.map((student) => (
                <option key={student.id} value={student.id}>
                  {student.full_name}
                  {student.room_preference && student.room_preference !== group.room_type
                    ? ` (asked for ${ROOM_TYPE_LABELS[student.room_preference].toLowerCase()})`
                    : ""}
                </option>
              ))}
            </Select>
            <label className="flex items-center gap-2 text-xs text-muted">
              <input type="checkbox" checked={anyType} onChange={(event) => setAnyType(event.target.checked)} />
              Also show students who asked for another room type
            </label>
            <Button variant="secondary" onClick={add} disabled={toAdd === "" || members.length >= capacity}>
              <Icon name="plus" size={16} />
              Add to group
            </Button>
            {members.length >= capacity && <p className="text-xs text-muted">The group is full. Remove someone to add another student.</p>}
            <p className="text-xs text-muted">
              Only students with a submitted questionnaire who are not in another proposed or approved group are listed. To use a
              student from another proposed group, reject or change that group first.
            </p>
          </div>
        </Card>

        <div className="flex flex-col gap-6">
          {members.length < 2 ? (
            <FormMessage tone="info">A group needs at least 2 students.</FormMessage>
          ) : previewError ? (
            <FormMessage tone="danger">{previewError}</FormMessage>
          ) : !preview ? (
            <LoadingState label="Recalculating compatibility…" />
          ) : (
            <>
              {preview.errors.map((text) => (
                <FormMessage key={text} tone="danger">
                  {text}
                </FormMessage>
              ))}
              {preview.warnings.map((text) => (
                <FormMessage key={text} tone="info">
                  {text}
                </FormMessage>
              ))}
              <Card
                title={changed ? "Updated compatibility" : "Current compatibility"}
                description={
                  changed ? `Before: ${group.result.room_score}% (${group.result.compatibility_level}). Nothing is saved yet.` : undefined
                }
              >
                <GroupCategories overall={preview.result.room_score} level={preview.result.compatibility_level} categories={preview.categories} />
              </Card>
              <Card title="Red flags" actions={<RedFlagBadges counts={preview.red_flag_counts} />}>
                <RedFlagList flags={preview.red_flags} showPair={members.length > 2} />
              </Card>
            </>
          )}
        </div>
      </div>

      {saveError && (
        <div className="mt-6">
          <FormMessage tone="danger">{saveError}</FormMessage>
        </div>
      )}
      <div className="sticky bottom-0 mt-6 flex flex-wrap justify-end gap-3 rounded-card bg-surface p-4 shadow-sm">
        <Button variant="outline" onClick={() => setMembers(group.result.members)} disabled={!changed}>
          Undo changes
        </Button>
        <Button onClick={() => setConfirming(true)} disabled={!canSave}>
          Save group
        </Button>
      </div>

      <Dialog
        open={confirming}
        title="Save the new group?"
        confirmLabel="Save group"
        busy={saving}
        onConfirm={save}
        onClose={() => setConfirming(false)}
      >
        {removed.length > 0 && <p>Remove: <b>{removed.map((m) => m.full_name).join(", ")}</b> (they go back to “No group yet”).</p>}
        {added.length > 0 && <p className="mt-1">Add: <b>{added.map((m) => m.full_name).join(", ")}</b>.</p>}
        {preview && (
          <p className="mt-2">
            New room score: <b>{preview.result.room_score}% ({preview.result.compatibility_level})</b>
            {preview.red_flag_counts.high > 0 && `, ${preview.red_flag_counts.high} high-severity red flags`}.
          </p>
        )}
        <p className="mt-2 text-muted">The group stays “Waiting for review”. You approve it and choose a room as a separate step.</p>
      </Dialog>
    </>
  );
}

export default function GroupEditPage() {
  usePageTitle("Change group");
  const groupId = Number(useParams().groupId);
  const load = useCallback((signal: AbortSignal) => api.manager.group(groupId, signal), [groupId]);
  const { data, error, loading, reload } = useApi(load);

  if (loading && !data) return <LoadingState label="Loading the group…" />;
  if (error || !data) return <ErrorState error={error} onRetry={reload} title="Could not load this group" />;

  return (
    <>
      <ButtonLink to={groupPath(data.id)} variant="outline" size="sm" className="mb-4">
        <Icon name="arrowLeft" size={16} />
        Back to the group
      </ButtonLink>
      <PageHeader
        eyebrow={`${ROOM_TYPE_LABELS[data.room_type]} · group #${data.id}`}
        title="Change group"
        description="Add or remove students. Compatibility is recalculated by the matching system before you save."
      />
      {data.status !== "proposed" ? (
        <FormMessage tone="info">This group is already {data.status}. Only groups waiting for review can be changed.</FormMessage>
      ) : (
        <Editor group={data} />
      )}
    </>
  );
}
