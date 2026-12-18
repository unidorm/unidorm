import { useEffect, useState } from "react";

import { api } from "../../services/api";
import { errorMessage } from "../../services/apiClient";
import type { ManagerGroup, ManagerGroupDetail, RoomOption } from "../../types/api";
import { ROOM_TYPE_LABELS } from "../../utils/studentProgress";
import { Dialog, FormMessage, LoadingState, Select } from "../ui";
import { roomName } from "./labels";

/**
 * The Housing Manager's final decision: choose a room and confirm. `mode="assign"` gives a room to a group
 * that was approved earlier without one. Nothing is saved until the manager presses the confirm button.
 */
export default function ApproveDialog({
  group,
  mode = "approve",
  initialRoomId,
  onClose,
  onDone,
}: {
  group: ManagerGroup | null;
  mode?: "approve" | "assign";
  initialRoomId?: number;
  onClose: () => void;
  onDone: (result: ManagerGroupDetail) => void;
}) {
  const [options, setOptions] = useState<RoomOption[] | null>(null);
  const [roomId, setRoomId] = useState<number | "">("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!group) return;
    const controller = new AbortController();
    setOptions(null);
    setError(null);
    api.manager
      .roomOptions(group.id, controller.signal)
      .then((rooms) => {
        setOptions(rooms);
        const preferred = rooms.find((room) => room.id === initialRoomId && room.fits) ?? rooms.find((room) => room.fits);
        setRoomId(preferred ? preferred.id : "");
      })
      .catch((reason) => !controller.signal.aborted && setError(errorMessage(reason)));
    return () => controller.abort();
  }, [group, initialRoomId]);

  if (!group) return <Dialog open={false} title="" onClose={onClose} />;

  const fitting = options?.filter((room) => room.fits) ?? [];
  const chosen = options?.find((room) => room.id === roomId);
  const confirm = async () => {
    if (roomId === "") return;
    setBusy(true);
    setError(null);
    try {
      const result =
        mode === "approve" ? await api.manager.approve(group.id, roomId) : await api.manager.assignRoom(group.id, roomId);
      onDone(result);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog
      open
      title={mode === "approve" ? "Approve this group?" : "Give this group a room?"}
      confirmLabel={mode === "approve" ? "Approve and assign room" : "Assign room"}
      confirmDisabled={roomId === ""}
      busy={busy}
      onConfirm={confirm}
      onClose={onClose}
    >
      <p>
        <b>{group.result.members.map((member) => member.full_name).join(", ")}</b> ·{" "}
        {ROOM_TYPE_LABELS[group.room_type]} · room score {group.result.room_score}% ({group.result.compatibility_level})
      </p>
      {group.red_flag_counts.high > 0 && (
        <div className="mt-3">
          <FormMessage tone="danger">
            This group has {group.red_flag_counts.high} high-severity red {group.red_flag_counts.high === 1 ? "flag" : "flags"}.
            Check them on the group page before you approve.
          </FormMessage>
        </div>
      )}
      <div className="mt-4">
        {options === null && !error ? (
          <LoadingState label="Loading rooms…" className="py-4" />
        ) : options && options.length === 0 ? (
          <FormMessage tone="info">No rooms exist yet. Add rooms on the Rooms page first.</FormMessage>
        ) : options && fitting.length === 0 ? (
          <FormMessage tone="info">
            No {ROOM_TYPE_LABELS[group.room_type].toLowerCase()} has {group.result.members.length} free places. Add a room
            or free one first.
          </FormMessage>
        ) : (
          options && (
            <Select label="Room" value={roomId} onChange={(event) => setRoomId(Number(event.target.value))}>
              {options.map((room) => (
                <option key={room.id} value={room.id} disabled={!room.fits}>
                  {roomName(room)} — {room.available_places} of {room.capacity} free{room.fits ? "" : ` (${room.reason})`}
                </option>
              ))}
            </Select>
          )
        )}
      </div>
      {chosen && (
        <p className="mt-3 text-muted">
          {group.result.members.length} students will be placed in {roomName(chosen)}. They will see their roommates and
          room number. This cannot be changed from the portal afterwards.
        </p>
      )}
      {error && (
        <div className="mt-3">
          <FormMessage tone="danger">{error}</FormMessage>
        </div>
      )}
    </Dialog>
  );
}
