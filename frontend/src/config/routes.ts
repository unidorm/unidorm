/** Single source of truth for application paths. Used by the router, the navigation and links. */
export const ROUTES = {
  auth: {
    login: "/login",
    register: "/register",
  },
  student: {
    root: "/student",
    home: "/student/home",
    accommodation: "/student/accommodation",
    roommateMatching: "/student/roommate-matching",
    // Under roommate-matching, so the sidebar keeps that item highlighted.
    survey: "/student/roommate-matching/survey",
    surveyReview: "/student/roommate-matching/review",
    matchingResults: "/student/roommate-matching/results",
    documents: "/student/documents",
    // Phase 5. Under documents, so the sidebar keeps "Documents" highlighted.
    agreement: "/student/documents/roommate-agreement",
    // Phase 6: feedback surveys and relocation requests.
    myRoom: "/student/my-room",
    payments: "/student/payments",
    help: "/student/help",
  },
  manager: {
    root: "/manager",
    rooms: "/manager/rooms",
    // Under rooms, so the sidebar keeps "Room groups" highlighted.
    roomGroup: "/manager/rooms/groups/:groupId",
    groupEdit: "/manager/rooms/groups/:groupId/edit",
    compare: "/manager/rooms/compare",
    // Phase 4
    roomList: "/manager/dorm-rooms",
    roomDetail: "/manager/dorm-rooms/:roomId",
    students: "/manager/students",
    compatibility: "/manager/compatibility",
    dashboard: "/manager/dashboard",
    // Phase 5
    agreements: "/manager/agreements",
    agreementDetail: "/manager/agreements/:agreementId",
    feedback: "/manager/feedback",
    relocations: "/manager/relocations",
  },
} as const;
