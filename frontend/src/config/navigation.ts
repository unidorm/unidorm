import type { PortalConfig, Portal } from "../types/navigation";
import { ROUTES } from "./routes";

/** Navigation for both portals. The two menus are intentionally different. */
export const PORTALS: Record<Portal, PortalConfig> = {
  student: {
    id: "student",
    sidebarLabel: "Student portal",
    subtitle: "Student accommodation · Jastar City",
    switchLabel: "Student",
    homePath: ROUTES.student.home,
    items: [
      { id: "home", label: "Home", path: ROUTES.student.home, icon: "home", status: "available" },
      {
        id: "accommodation",
        label: "Accommodation",
        path: ROUTES.student.accommodation,
        icon: "building",
        status: "available",
      },
      {
        id: "roommate-matching",
        label: "Roommate matching",
        path: ROUTES.student.roommateMatching,
        icon: "users",
        status: "module",
      },
      { id: "documents", label: "Documents", path: ROUTES.student.documents, icon: "file", status: "available" },
      { id: "my-room", label: "My room", path: ROUTES.student.myRoom, icon: "door", status: "available" },
      { id: "payments", label: "Payments", path: ROUTES.student.payments, icon: "card", status: "later" },
      { id: "help", label: "Help", path: ROUTES.student.help, icon: "help", status: "available" },
    ],
  },
  manager: {
    id: "manager",
    sidebarLabel: "Housing office",
    subtitle: "Housing Office · Jastar City",
    switchLabel: "Housing manager",
    homePath: ROUTES.manager.dashboard,
    items: [
      { id: "dashboard", label: "Dashboard", path: ROUTES.manager.dashboard, icon: "dashboard", status: "available" },
      { id: "rooms", label: "Room groups", path: ROUTES.manager.rooms, icon: "door", status: "available" },
      { id: "room-list", label: "Rooms", path: ROUTES.manager.roomList, icon: "building", status: "available" },
      { id: "students", label: "Students", path: ROUTES.manager.students, icon: "users", status: "available" },
      {
        id: "agreements",
        label: "Agreements",
        path: ROUTES.manager.agreements,
        icon: "file",
        status: "available",
      },
      {
        id: "compatibility",
        label: "Compatibility",
        path: ROUTES.manager.compatibility,
        icon: "chart",
        status: "available",
      },
      {
        id: "feedback",
        label: "Feedback surveys",
        path: ROUTES.manager.feedback,
        icon: "message",
        status: "available",
      },
      {
        id: "relocations",
        label: "Relocation requests",
        path: ROUTES.manager.relocations,
        icon: "swap",
        status: "available",
      },
    ],
  },
};

export const PORTAL_ORDER: Portal[] = ["student", "manager"];
