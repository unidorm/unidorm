import { ROUTES } from "../../config/routes";
import type { GroupStatus, RoomRef, RoomStatus, Severity, StudentStatus } from "../../types/api";
import type { Tone } from "../../types/ui";

export const GROUP_STATUS: Record<GroupStatus, { label: string; tone: Tone }> = {
  proposed: { label: "Waiting for review", tone: "warning" },
  approved: { label: "Approved", tone: "success" },
  rejected: { label: "Rejected", tone: "danger" },
};

export const ROOM_STATUS: Record<RoomStatus, { label: string; tone: Tone }> = {
  available: { label: "Available", tone: "success" },
  partially_occupied: { label: "Partly occupied", tone: "warning" },
  full: { label: "Full", tone: "neutral" },
};

export const STUDENT_STATUS: Record<StudentStatus, { label: string; tone: Tone }> = {
  assigned: { label: "In a room", tone: "success" },
  approved: { label: "Approved, no room yet", tone: "accent" },
  proposed: { label: "Proposed group", tone: "warning" },
  waiting: { label: "No group yet", tone: "neutral" },
  no_questionnaire: { label: "Questionnaire not submitted", tone: "neutral" },
  no_room_type: { label: "No room type", tone: "neutral" },
  single_room: { label: "Single room", tone: "neutral" },
};

export const SEVERITY: Record<Severity, { label: string; tone: Tone }> = {
  high: { label: "High", tone: "danger" },
  medium: { label: "Medium", tone: "warning" },
};

export const roomName = (room: RoomRef) => `Room ${room.number} · ${room.building}`;
export const roomPath = (id: number) => ROUTES.manager.roomDetail.replace(":roomId", String(id));
export const groupEditPath = (id: number) => ROUTES.manager.groupEdit.replace(":groupId", String(id));
