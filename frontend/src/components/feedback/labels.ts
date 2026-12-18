import type { RelocationReason, RelocationStatus, RoomRef } from "../../types/api";
import type { Tone } from "../../types/ui";

/** Phase 6 labels shared by the student and manager pages. */
export const RELOCATION_STATUS: Record<RelocationStatus, { label: string; tone: Tone }> = {
  pending: { label: "Pending", tone: "warning" },
  approved: { label: "Approved", tone: "success" },
  rejected: { label: "Rejected", tone: "danger" },
  cancelled: { label: "Cancelled", tone: "neutral" },
};

export const RELOCATION_REASONS: Array<{ value: RelocationReason; label: string }> = [
  { value: "roommate_conflict", label: "Conflict with roommates" },
  { value: "noise", label: "Noise" },
  { value: "cleanliness", label: "Cleanliness" },
  { value: "schedule", label: "Different daily schedules" },
  { value: "health", label: "Health or accessibility" },
  { value: "room_condition", label: "Room condition" },
  { value: "other", label: "Other" },
];

export const RATING_LABELS = ["Very bad", "Bad", "OK", "Good", "Very good"];

export function roomLabel(room: RoomRef | null): string {
  return room ? `Room ${room.number} · ${room.building}` : "No room";
}

/** Same look as the Input and Select components. */
export const textareaClass =
  "w-full min-h-24 resize-y rounded-control border border-border bg-surface-sunken px-3 py-2.5 text-sm text-text hover:border-border-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30";
