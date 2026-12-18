import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import PageHeader from "../../components/layout/PageHeader";
import { ROOM_STATUS, roomPath } from "../../components/manager/labels";
import { Button, Card, Dialog, ErrorState, FormMessage, Icon, Input, LoadingState, Pill, Select } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { usePageTitle } from "../../hooks/usePageTitle";
import { api } from "../../services/api";
import { errorMessage } from "../../services/apiClient";
import type { Room, RoomStatus } from "../../types/api";
import { ROOM_TYPE_LABELS } from "../../utils/studentProgress";

const EMPTY = { building: "", number: "", floor: "", capacity: "2" };

function AddRoomDialog({ open, onClose, onAdded }: { open: boolean; onClose: () => void; onAdded: (room: Room) => void }) {
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event?: FormEvent) => {
    event?.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const room = await api.manager.createRoom({
        building: form.building,
        number: form.number,
        floor: form.floor === "" ? null : Number(form.floor),
        capacity: Number(form.capacity),
      });
      setForm(EMPTY);
      onAdded(room);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog
      open={open}
      title="Add a room"
      confirmLabel="Add room"
      busy={busy}
      confirmDisabled={!form.building.trim() || !form.number.trim()}
      onConfirm={() => submit()}
      onClose={onClose}
    >
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Input
          className="sm:col-span-2"
          label="Building / dormitory"
          placeholder="Jastar City, Block A"
          value={form.building}
          onChange={(event) => setForm({ ...form, building: event.target.value })}
          required
        />
        <Input
          label="Room number"
          placeholder="204"
          value={form.number}
          onChange={(event) => setForm({ ...form, number: event.target.value })}
          required
        />
        <Input
          label="Floor (optional)"
          type="number"
          value={form.floor}
          onChange={(event) => setForm({ ...form, floor: event.target.value })}
        />
        <Select
          className="sm:col-span-2"
          label="Capacity"
          value={form.capacity}
          onChange={(event) => setForm({ ...form, capacity: event.target.value })}
        >
          <option value="1">1 · {ROOM_TYPE_LABELS.single}</option>
          <option value="2">2 · {ROOM_TYPE_LABELS.double}</option>
          <option value="3">3 · {ROOM_TYPE_LABELS.triple}</option>
          <option value="4">4 · {ROOM_TYPE_LABELS.quad}</option>
        </Select>
        <button type="submit" hidden />
      </form>
      {error && (
        <div className="mt-3">
          <FormMessage tone="danger">{error}</FormMessage>
        </div>
      )}
    </Dialog>
  );
}

export default function RoomListPage() {
  usePageTitle("Rooms");
  const { data, error, loading, reload } = useApi(api.manager.rooms);
  const [adding, setAdding] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [building, setBuilding] = useState("");
  const [status, setStatus] = useState<RoomStatus | "">("");

  if (loading && !data) return <LoadingState label="Loading rooms…" />;
  if (error || !data) return <ErrorState error={error} onRetry={reload} title="Could not load rooms" />;

  const buildings = [...new Set(data.map((room) => room.building))];
  const rooms = data.filter((room) => (!building || room.building === building) && (!status || room.status === status));

  return (
    <>
      <PageHeader
        eyebrow="Housing Office · Jastar City"
        title="Rooms"
        description="Every dormitory room with its capacity and the students placed in it."
        actions={
          <Button onClick={() => setAdding(true)}>
            <Icon name="plus" size={18} />
            Add room
          </Button>
        }
      />
      {message && (
        <div className="mb-4">
          <FormMessage tone="success">{message}</FormMessage>
        </div>
      )}

      <Card>
        <div className="mb-4 flex flex-wrap gap-3">
          <Select label="Building" value={building} onChange={(event) => setBuilding(event.target.value)} className="w-64">
            <option value="">All buildings</option>
            {buildings.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </Select>
          <Select
            label="Status"
            value={status}
            onChange={(event) => setStatus(event.target.value as RoomStatus | "")}
            className="w-52"
          >
            <option value="">All statuses</option>
            {Object.entries(ROOM_STATUS).map(([value, item]) => (
              <option key={value} value={value}>
                {item.label}
              </option>
            ))}
          </Select>
        </div>
        {data.length === 0 ? (
          <div className="rounded-card bg-surface-sunken px-6 py-10 text-center">
            <p className="font-display font-semibold">No rooms yet</p>
            <p className="mx-auto mt-1 max-w-md text-sm text-muted">
              Add rooms here, or load a building layout with <code>python -m app.db.rooms_seed</code> on the server.
            </p>
          </div>
        ) : rooms.length === 0 ? (
          <p className="text-sm text-muted">No rooms match these filters.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[44rem] text-left text-sm">
              <thead>
                <tr className="border-b border-border text-xs text-muted">
                  <th className="py-2 font-semibold">Room</th>
                  <th className="py-2 font-semibold">Building</th>
                  <th className="py-2 font-semibold">Type</th>
                  <th className="py-2 text-right font-semibold">Capacity</th>
                  <th className="py-2 text-right font-semibold">Assigned</th>
                  <th className="py-2 text-right font-semibold">Free</th>
                  <th className="py-2 pl-4 font-semibold">Status</th>
                  <th className="py-2 font-semibold">
                    <span className="sr-only">Open</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {rooms.map((room) => (
                  <tr key={room.id}>
                    <td className="py-2.5 font-semibold">
                      <Link to={roomPath(room.id)} className="hover:underline">
                        {room.number}
                      </Link>
                      {room.floor !== null && <span className="block text-xs font-normal text-muted">Floor {room.floor}</span>}
                    </td>
                    <td className="py-2.5">{room.building}</td>
                    <td className="py-2.5">{ROOM_TYPE_LABELS[room.room_type]}</td>
                    <td className="py-2.5 text-right tabular-nums">{room.capacity}</td>
                    <td className="py-2.5 text-right tabular-nums">{room.occupants_count}</td>
                    <td className="py-2.5 text-right tabular-nums">{room.available_places}</td>
                    <td className="py-2.5 pl-4">
                      <span className="inline-flex flex-wrap gap-1.5">
                        <Pill tone={ROOM_STATUS[room.status].tone}>{ROOM_STATUS[room.status].label}</Pill>
                        {room.fitting_groups > 0 && (
                          <Pill tone="accent">
                            {room.fitting_groups} fitting {room.fitting_groups === 1 ? "group" : "groups"}
                          </Pill>
                        )}
                      </span>
                    </td>
                    <td className="py-2.5 text-right">
                      <Link to={roomPath(room.id)} className="text-sm font-semibold text-accent hover:underline">
                        Details
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <AddRoomDialog
        open={adding}
        onClose={() => setAdding(false)}
        onAdded={(room) => {
          setAdding(false);
          setMessage(`Room ${room.number} in ${room.building} was added.`);
          reload();
        }}
      />
    </>
  );
}
