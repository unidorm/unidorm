import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import PageHeader from "../../components/layout/PageHeader";
import { GROUP_STATUS, STUDENT_STATUS, roomName, roomPath } from "../../components/manager/labels";
import { LEVEL_TONE } from "../../components/matching/levels";
import { Card, ErrorState, Icon, Input, LoadingState, Pill, Select } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { usePageTitle } from "../../hooks/usePageTitle";
import { api } from "../../services/api";
import type { ManagerStudent, RoomType, StudentStatus } from "../../types/api";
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
            <table className="w-full min-w-[56rem] text-left text-sm">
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
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
