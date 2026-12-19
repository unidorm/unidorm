import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import PageHeader from "../../components/layout/PageHeader";
import { GROUP_STATUS, STUDENT_STATUS, roomName, roomPath } from "../../components/manager/labels";
import { LEVEL_TONE } from "../../components/matching/levels";
import { Button, Card, Dialog, ErrorState, FormMessage, Icon, Input, LoadingState, Pill, Select } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { usePageTitle } from "../../hooks/usePageTitle";
import { api } from "../../services/api";
import { errorMessage } from "../../services/apiClient";
import type { ManagerStudent, RoomOption, RoomType, StudentStatus } from "../../types/api";
import { GENDER_LABELS, ROOM_TYPE_LABELS } from "../../utils/studentProgress";
import { groupPath } from "./RoomsPage";

const QUESTIONNAIRE: Record<ManagerStudent["questionnaire"], string> = {
  not_started: "Not started",
  draft: "In progress",
  submitted: "Submitted",
};

/** All students with their room type, group and room. Filters run on the server. */
export default function StudentsPage() {
  usePageTitle("Students");
  const [params, setParams] = useSearchParams();
  const status = (params.get("status") ?? "") as StudentStatus | "";
  const roomType = (params.get("room_type") ?? "") as RoomType | "";
  const roomId = params.get("room_id") ? Number(params.get("room_id")) : "";
  const [search, setSearch] = useState(params.get("q") ?? "");
  const [query, setQuery] = useState(search);
  const rooms = useApi(api.manager.rooms);
  const [students, setStudents] = useState<ManagerStudent[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [version, setVersion] = useState(0);
  const [placing, setPlacing] = useState<ManagerStudent | null>(null);
  const [removing, setRemoving] = useState<ManagerStudent | null>(null);
  const [removeBusy, setRemoveBusy] = useState(false);
  const [removeError, setRemoveError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<ManagerStudent | null>(null);
  const [retyping, setRetyping] = useState<ManagerStudent | null>(null);
  const changed = () => {
    setVersion((value) => value + 1);
    rooms.reload();
  };

  const confirmRemove = async () => {
    if (!removing) return;
    setRemoveBusy(true);
    setRemoveError(null);
    try {
      await api.manager.removeSingleRoom(removing.id);
      setRemoving(null);
      changed();
    } catch (reason) {
      setRemoveError(errorMessage(reason));
    } finally {
      setRemoveBusy(false);
    }
  };

  // Wait until typing pauses before searching.
  useEffect(() => {
    const timer = setTimeout(() => setQuery(search), 300);
    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    const controller = new AbortController();
    setError(null);
    api.manager
      .students({ q: query, status, room_type: roomType, room_id: roomId }, controller.signal)
      .then((rows) => !controller.signal.aborted && setStudents(rows))
      .catch((reason) => !controller.signal.aborted && setError(reason));
    return () => controller.abort();
  }, [query, status, roomType, roomId, version]);

  const setFilter = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  };

  return (
    <>
      <PageHeader
        eyebrow="Housing Office · Jastar City"
        title="Students"
        description="Registered students, the room type they asked for, their roommate group and their room."
      />
      <Card>
        <div className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Input
            label="Search"
            placeholder="Name or email"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            startAdornment={<Icon name="search" size={18} />}
          />
          <Select label="Status" value={status} onChange={(event) => setFilter("status", event.target.value)}>
            <option value="">All statuses</option>
            {Object.entries(STUDENT_STATUS).map(([value, item]) => (
              <option key={value} value={value}>
                {item.label}
              </option>
            ))}
          </Select>
          <Select label="Room type" value={roomType} onChange={(event) => setFilter("room_type", event.target.value)}>
            <option value="">All room types</option>
            {Object.entries(ROOM_TYPE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
          <Select label="Room" value={roomId} onChange={(event) => setFilter("room_id", event.target.value)}>
            <option value="">Any room</option>
            {(rooms.data ?? []).map((room) => (
              <option key={room.id} value={room.id}>
                {roomName(room)}
              </option>
            ))}
          </Select>
        </div>

        {error ? (
          <ErrorState error={error} onRetry={() => setVersion((v) => v + 1)} title="Could not load students" />
        ) : students === null ? (
          <LoadingState label="Loading students…" />
        ) : students.length === 0 ? (
          <p className="py-6 text-center text-sm text-muted">No students match these filters.</p>
        ) : (
          <div className="overflow-x-auto">
            <p className="mb-2 text-xs text-muted">{students.length} students</p>
            <table className="w-full min-w-[64rem] text-left text-sm">
              <thead>
                <tr className="border-b border-border text-xs text-muted">
                  <th className="py-2 font-semibold">Student</th>
                  <th className="py-2 font-semibold">Gender</th>
                  <th className="py-2 font-semibold">Room type</th>
                  <th className="py-2 font-semibold">Questionnaire</th>
                  <th className="py-2 font-semibold">Group members</th>
                  <th className="py-2 font-semibold">Group status</th>
                  <th className="py-2 font-semibold">Compatibility</th>
                  <th className="py-2 font-semibold">Room</th>
                  <th className="py-2">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {students.map((student) => (
                  <tr key={student.id} className="align-top">
                    <td className="py-2.5">
                      <span className="font-semibold">{student.full_name}</span>
                      <span className="block text-xs text-muted">{student.email}</span>
                    </td>
                    <td className="py-2.5">{student.gender ? GENDER_LABELS[student.gender] : "—"}</td>
                    <td className="py-2.5">{student.room_preference ? ROOM_TYPE_LABELS[student.room_preference] : "—"}</td>
                    <td className="py-2.5 text-muted">{QUESTIONNAIRE[student.questionnaire]}</td>
                    <td className="py-2.5">
                      {student.group ? (
                        <Link to={groupPath(student.group.id)} className="hover:underline">
                          {student.group.members
                            .filter((member) => member.id !== student.id)
                            .map((member) => member.full_name)
                            .join(", ")}
                        </Link>
                      ) : (
                        <span className="text-muted">—</span>
                      )}
                    </td>
                    <td className="py-2.5">
                      {student.group ? (
                        <Pill tone={GROUP_STATUS[student.group.status].tone}>{GROUP_STATUS[student.group.status].label}</Pill>
                      ) : (
                        <Pill tone={STUDENT_STATUS[student.status].tone}>{STUDENT_STATUS[student.status].label}</Pill>
                      )}
                    </td>
                    <td className="py-2.5">
                      {student.group ? (
                        <Pill tone={LEVEL_TONE[student.group.compatibility_level]}>
                          {student.group.room_score}% · {student.group.compatibility_level}
                        </Pill>
                      ) : (
                        <span className="text-muted">—</span>
                      )}
                    </td>
                    <td className="py-2.5">
                      {student.room ? (
                        <Link to={roomPath(student.room.id)} className="font-semibold text-accent hover:underline">
                          {student.room.number}
                          <span className="block text-xs font-normal text-muted">{student.room.building}</span>
                        </Link>
                      ) : (
                        <span className="text-muted">—</span>
                      )}
                    </td>
                    <td className="py-2.5 text-right">
                      <div className="flex flex-wrap justify-end gap-2">
                      {student.status === "single_room" && (
                        <Button size="sm" onClick={() => setPlacing(student)}>
                          Assign room
                        </Button>
                      )}
                      {student.room && !student.group && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            setRemoveError(null);
                            setRemoving(student);
                          }}
                        >
                          Remove
                        </Button>
                      )}
                      {!student.group && !student.room && (
                        <Button size="sm" variant="outline" onClick={() => setRetyping(student)}>
                          Room type
                        </Button>
                      )}
                      {student.group?.status !== "approved" && (
                        <Button size="sm" variant="outline" onClick={() => setDeleting(student)}>
                          Delete
                        </Button>
                      )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {deleting && (
        <DeleteStudentDialog
          student={deleting}
          onClose={() => setDeleting(null)}
          onDone={() => {
            setDeleting(null);
            changed();
          }}
        />
      )}
      {retyping && (
        <RoomTypeDialog
          student={retyping}
          onClose={() => setRetyping(null)}
          onDone={() => {
            setRetyping(null);
            changed();
          }}
        />
      )}
      {placing && (
        <SingleRoomDialog
          student={placing}
          onClose={() => setPlacing(null)}
          onDone={() => {
            setPlacing(null);
            changed();
          }}
        />
      )}
      <Dialog
        open={removing !== null}
        title="Take the single room away?"
        confirmLabel="Remove from room"
        danger
        busy={removeBusy}
        onConfirm={confirmRemove}
        onClose={() => !removeBusy && setRemoving(null)}
      >
        {removing && (
          <div className="grid gap-3">
            <p>
              {removing.full_name} will no longer live in room {removing.room?.number}. Their single-room request stays,
              so you can give them another room.
            </p>
            {removeError && <FormMessage tone="danger">{removeError}</FormMessage>}
          </div>
        )}
      </Dialog>
    </>
  );
}

/** The manager's decision for a single-room request: choose a free single room. */
function SingleRoomDialog({
  student,
  onClose,
  onDone,
}: {
  student: ManagerStudent;
  onClose: () => void;
  onDone: () => void;
}) {
  const [options, setOptions] = useState<RoomOption[] | null>(null);
  const [roomId, setRoomId] = useState<number | "">("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    api.manager
      .singleRoomOptions(student.id, controller.signal)
      .then((rows) => {
        if (controller.signal.aborted) return;
        setOptions(rows);
        const first = rows.find((row) => row.fits);
        if (first) setRoomId(first.id);
      })
      .catch((reason) => !controller.signal.aborted && setError(errorMessage(reason)));
    return () => controller.abort();
  }, [student.id]);

  const free = (options ?? []).filter((option) => option.fits);

  const confirm = async () => {
    if (roomId === "") return;
    setBusy(true);
    setError(null);
    try {
      await api.manager.assignSingleRoom(student.id, roomId);
      onDone();
    } catch (reason) {
      setError(errorMessage(reason));
      setBusy(false);
    }
  };

  return (
    <Dialog
      open
      title={`Single room for ${student.full_name}`}
      confirmLabel="Assign room"
      busy={busy}
      confirmDisabled={roomId === ""}
      onConfirm={confirm}
      onClose={() => !busy && onClose()}
    >
      <div className="grid gap-3">
        <p>The student asked to live alone. Choose a free single room; the student sees it on their Home page.</p>
        {options === null && !error ? (
          <LoadingState label="Loading rooms…" />
        ) : free.length === 0 ? (
          <FormMessage tone="info">
            There is no free single room. Add one on the Rooms page (capacity 1).
          </FormMessage>
        ) : (
          <Select label="Room" value={roomId} onChange={(event) => setRoomId(Number(event.target.value))}>
            {free.map((option) => (
              <option key={option.id} value={option.id}>
                {roomName(option)}
              </option>
            ))}
          </Select>
        )}
        {error && <FormMessage tone="danger">{error}</FormMessage>}
      </div>
    </Dialog>
  );
}

/** Removes a wrong or duplicate account. This cannot be undone. */
function DeleteStudentDialog({
  student,
  onClose,
  onDone,
}: {
  student: ManagerStudent;
  onClose: () => void;
  onDone: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const confirm = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.manager.deleteStudent(student.id);
      onDone();
    } catch (reason) {
      setError(errorMessage(reason));
      setBusy(false);
    }
  };

  return (
    <Dialog
      open
      title={`Delete ${student.full_name}?`}
      confirmLabel="Delete student"
      danger
      busy={busy}
      onConfirm={confirm}
      onClose={() => !busy && onClose()}
    >
      <div className="grid gap-3">
        <p>
          The account {student.email} and all its answers are deleted for good. Use this for duplicates or wrongly
          filled accounts. The student can register again later.
        </p>
        {student.group && <p>Their proposed group is removed too, so the other students can be grouped again.</p>}
        {error && <FormMessage tone="danger">{error}</FormMessage>}
      </div>
    </Dialog>
  );
}

/** The student asked for another room type after the questionnaire. Only before they are in a group or a room. */
function RoomTypeDialog({
  student,
  onClose,
  onDone,
}: {
  student: ManagerStudent;
  onClose: () => void;
  onDone: () => void;
}) {
  const [roomType, setRoomType] = useState<RoomType>(student.room_preference ?? "double");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const confirm = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.manager.changeRoomType(student.id, roomType);
      onDone();
    } catch (reason) {
      setError(errorMessage(reason));
      setBusy(false);
    }
  };

  return (
    <Dialog
      open
      title={`Room type for ${student.full_name}`}
      confirmLabel="Save room type"
      busy={busy}
      confirmDisabled={roomType === student.room_preference}
      onConfirm={confirm}
      onClose={() => !busy && onClose()}
    >
      <div className="grid gap-3">
        <p>The new room type is used the next time you run matching.</p>
        <Select label="Room type" value={roomType} onChange={(event) => setRoomType(event.target.value as RoomType)}>
          {Object.entries(ROOM_TYPE_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </Select>
        {error && <FormMessage tone="danger">{error}</FormMessage>}
      </div>
    </Dialog>
  );
}
