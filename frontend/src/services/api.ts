import type {
  Agreement,
  AgreementStatus,
  AgreementUpdate,
  GroupAgreement,
  ManagerAgreement,
  SigningStatus,
  StudentAgreement,
  AnswerMap,
  GroupPreview,
  GroupRedFlag,
  Severity,
  GroupStatus,
  ManagerDashboardStats,
  ManagerGroup,
  ManagerGroupDetail,
  ManagerStudent,
  Room,
  RoomDetail,
  RoomInput,
  RoomOption,
  StudentFilters,
  AuthResponse,
  Dashboard,
  GroupDetail,
  MatchingOverview,
  RoommateGroupDetail,
  RoommateGroupSummary,
  StudentMatching,
  RoomPreference,
  RoomType,
  SurveyResponse,
  SurveyStructure,
  User,
  Gender,
  FeedbackRatings,
  ManagerFeedbackRound,
  ManagerRelocation,
  RelocationInput,
  RelocationStatus,
  StudentFeedback,
  StudentRelocations,
} from "../types/api";
import { apiRequest } from "./apiClient";

/** One function per backend endpoint, so pages never build URLs themselves. */
export const api = {
  auth: {
    register: (data: { full_name: string; email: string; password: string }) =>
      apiRequest<AuthResponse>("/api/auth/register", { method: "POST", body: data }),
    login: (data: { email: string; password: string }) =>
      apiRequest<AuthResponse>("/api/auth/login", { method: "POST", body: data }),
    logout: () => apiRequest<void>("/api/auth/logout", { method: "POST" }),
    me: (signal?: AbortSignal) => apiRequest<User>("/api/auth/me", { signal }),
    changePassword: (currentPassword: string, newPassword: string) =>
      apiRequest<void>("/api/auth/password", {
        method: "PUT",
        body: { current_password: currentPassword, new_password: newPassword },
      }),
  },
  student: {
    dashboard: (signal?: AbortSignal) => apiRequest<Dashboard>("/api/student/dashboard", { signal }),
    roomPreference: (signal?: AbortSignal) => apiRequest<RoomPreference>("/api/student/room-preference", { signal }),
    setRoomPreference: (roomType: RoomType) =>
      apiRequest<RoomPreference>("/api/student/room-preference", { method: "PUT", body: { room_type: roomType } }),
    setGender: (gender: Gender) =>
      apiRequest<{ gender: Gender | null; can_change: boolean }>("/api/student/gender", {
        method: "PUT",
        body: { gender },
      }),
    /** Phase 3: the student's approved room and compatibility with each roommate. */
    matching: (signal?: AbortSignal) => apiRequest<StudentMatching>("/api/student/matching", { signal }),
    /** Phase 5: the signed-in student's roommate agreement. The student is always the signed-in user. */
    agreement: (signal?: AbortSignal) => apiRequest<StudentAgreement>("/api/student/agreement", { signal }),
    agreementById: (agreementId: number, signal?: AbortSignal) =>
      apiRequest<Agreement>(`/api/student/agreements/${agreementId}`, { signal }),
    agreementStatus: (signal?: AbortSignal) => apiRequest<SigningStatus>("/api/student/agreement/status", { signal }),
    saveAgreement: (data: AgreementUpdate) => apiRequest<Agreement>("/api/student/agreement", { method: "PUT", body: data }),
    signAgreement: (version: number, confirmed: boolean) =>
      apiRequest<Agreement>("/api/student/agreement/sign", { method: "POST", body: { version, confirmed } }),
    /** Phase 6: feedback surveys and relocation requests (only for students who live in a room). */
    feedback: (signal?: AbortSignal) => apiRequest<StudentFeedback>("/api/student/feedback", { signal }),
    answerFeedback: (roundKey: string, ratings: FeedbackRatings, comment: string) =>
      apiRequest<StudentFeedback>(`/api/student/feedback/${encodeURIComponent(roundKey)}`, {
        method: "POST",
        body: { ratings, comment: comment || null },
      }),
    relocations: (signal?: AbortSignal) => apiRequest<StudentRelocations>("/api/student/relocations", { signal }),
    requestRelocation: (data: RelocationInput) =>
      apiRequest<StudentRelocations>("/api/student/relocations", { method: "POST", body: data }),
    cancelRelocation: (requestId: number) =>
      apiRequest<StudentRelocations>(`/api/student/relocations/${requestId}/cancel`, { method: "POST" }),
  },
  /** Phase 3, Housing Office only. All scores are calculated by the backend. */
  matching: {
    overview: (signal?: AbortSignal) => apiRequest<MatchingOverview>("/api/matching/overview", { signal }),
    run: () => apiRequest<MatchingOverview>("/api/matching/runs", { method: "POST", timeoutMs: 60000 }),
    compare: (userIds: number[]) =>
      apiRequest<GroupDetail>("/api/matching/compare", { method: "POST", body: { user_ids: userIds } }),
    group: (groupId: number, signal?: AbortSignal) =>
      apiRequest<RoommateGroupDetail>(`/api/matching/groups/${groupId}`, { signal }),
    approve: (groupId: number) =>
      apiRequest<RoommateGroupSummary>(`/api/matching/groups/${groupId}/approve`, { method: "POST" }),
    reject: (groupId: number) =>
      apiRequest<RoommateGroupSummary>(`/api/matching/groups/${groupId}/reject`, { method: "POST" }),
  },
  /** Phase 4, Housing Office only. Nothing is approved without an explicit approve call. */
  manager: {
    dashboard: (signal?: AbortSignal) => apiRequest<ManagerDashboardStats>("/api/manager/dashboard", { signal }),
    rooms: (signal?: AbortSignal) => apiRequest<Room[]>("/api/manager/rooms", { signal }),
    room: (roomId: number, signal?: AbortSignal) => apiRequest<RoomDetail>(`/api/manager/rooms/${roomId}`, { signal }),
    createRoom: (data: RoomInput) => apiRequest<Room>("/api/manager/rooms", { method: "POST", body: data }),
    students: (filters: StudentFilters = {}, signal?: AbortSignal) => {
      const params = new URLSearchParams();
      for (const [key, value] of Object.entries(filters)) {
        if (value !== undefined && value !== "" && value !== null) params.set(key, String(value));
      }
      const query = params.toString();
      return apiRequest<ManagerStudent[]>(`/api/manager/students${query ? `?${query}` : ""}`, { signal });
    },
    groups: (status?: GroupStatus, signal?: AbortSignal) =>
      apiRequest<ManagerGroup[]>(`/api/manager/groups${status ? `?status=${status}` : ""}`, { signal }),
    redFlags: (filters: { status?: GroupStatus; severity?: Severity } = {}, signal?: AbortSignal) => {
      const params = new URLSearchParams(
        Object.entries(filters).filter((entry): entry is [string, GroupStatus | Severity] => Boolean(entry[1])),
      ).toString();
      return apiRequest<GroupRedFlag[]>(`/api/manager/red-flags${params ? `?${params}` : ""}`, { signal });
    },
    group: (groupId: number, signal?: AbortSignal) =>
      apiRequest<ManagerGroupDetail>(`/api/manager/groups/${groupId}`, { signal }),
    roomOptions: (groupId: number, signal?: AbortSignal) =>
      apiRequest<RoomOption[]>(`/api/manager/groups/${groupId}/room-options`, { signal }),
    preview: (userIds: number[], groupId?: number) =>
      apiRequest<GroupPreview>("/api/manager/groups/preview", {
        method: "POST",
        body: { user_ids: userIds, group_id: groupId ?? null },
      }),
    updateMembers: (groupId: number, userIds: number[]) =>
      apiRequest<ManagerGroupDetail>(`/api/manager/groups/${groupId}/members`, {
        method: "PUT",
        body: { user_ids: userIds },
      }),
    approve: (groupId: number, roomId: number) =>
      apiRequest<ManagerGroupDetail>(`/api/manager/groups/${groupId}/approve`, { method: "POST", body: { room_id: roomId } }),
    /** Phase 5: roommate agreements and their signing progress. */
    agreements: (status?: AgreementStatus, signal?: AbortSignal) =>
      apiRequest<ManagerAgreement[]>(`/api/manager/agreements${status ? `?status=${status}` : ""}`, { signal }),
    agreement: (agreementId: number, signal?: AbortSignal) =>
      apiRequest<Agreement>(`/api/manager/agreements/${agreementId}`, { signal }),
    groupAgreement: (groupId: number, signal?: AbortSignal) =>
      apiRequest<GroupAgreement>(`/api/manager/groups/${groupId}/agreement`, { signal }),
    createAgreement: (groupId: number) =>
      apiRequest<GroupAgreement>(`/api/manager/groups/${groupId}/agreement`, { method: "POST" }),
    revokeGroup: (groupId: number) =>
      apiRequest<GroupAgreement>(`/api/manager/groups/${groupId}/revoke`, { method: "POST" }),
    /** Single rooms: the manager places a single-room student alone in a free single room. */
    singleRoomOptions: (userId: number, signal?: AbortSignal) =>
      apiRequest<RoomOption[]>(`/api/manager/students/${userId}/single-room-options`, { signal }),
    assignSingleRoom: (userId: number, roomId: number) =>
      apiRequest<ManagerStudent>(`/api/manager/students/${userId}/single-room`, { method: "POST", body: { room_id: roomId } }),
    removeSingleRoom: (userId: number) =>
      apiRequest<ManagerStudent>(`/api/manager/students/${userId}/single-room`, { method: "DELETE" }),
    /** Manager tools: a group made by hand, a temporary password, a new room type. */
    createGroup: (userIds: number[]) =>
      apiRequest<ManagerGroupDetail>("/api/manager/groups", { method: "POST", body: { user_ids: userIds } }),
    resetPassword: (userId: number) =>
      apiRequest<{ temporary_password: string }>(`/api/manager/students/${userId}/reset-password`, { method: "POST" }),
    changeRoomType: (userId: number, roomType: RoomType) =>
      apiRequest<ManagerStudent>(`/api/manager/students/${userId}/room-type`, { method: "PUT", body: { room_type: roomType } }),
    /** Phase 6: feedback results (anonymous) and relocation requests. */
    feedback: (signal?: AbortSignal) => apiRequest<ManagerFeedbackRound[]>("/api/manager/feedback", { signal }),
    setFeedbackOpen: (roundKey: string, open: boolean) =>
      apiRequest<ManagerFeedbackRound[]>(
        `/api/manager/feedback/${encodeURIComponent(roundKey)}/${open ? "open" : "close"}`,
        { method: "POST" },
      ),
    relocations: (status?: RelocationStatus, signal?: AbortSignal) =>
      apiRequest<ManagerRelocation[]>(`/api/manager/relocations${status ? `?status=${status}` : ""}`, { signal }),
    decideRelocation: (requestId: number, decision: "approved" | "rejected", comment: string) =>
      apiRequest<ManagerRelocation>(`/api/manager/relocations/${requestId}/decision`, {
        method: "POST",
        body: { decision, comment: comment || null },
      }),
    assignRoom: (groupId: number, roomId: number) =>
      apiRequest<ManagerGroupDetail>(`/api/manager/groups/${groupId}/assign-room`, {
        method: "POST",
        body: { room_id: roomId },
      }),
  },
  survey: {
    structure: (signal?: AbortSignal) => apiRequest<SurveyStructure>("/api/survey", { signal }),
    response: (signal?: AbortSignal) => apiRequest<SurveyResponse>("/api/survey/response", { signal }),
    /** Saves the given answers; an empty list clears that answer. */
    saveAnswers: (answers: AnswerMap) =>
      apiRequest<SurveyResponse>("/api/survey/response/answers", {
        method: "PUT",
        body: {
          answers: Object.entries(answers).map(([questionId, optionIds]) => ({
            question_id: Number(questionId),
            option_ids: optionIds,
          })),
        },
      }),
    submit: () => apiRequest<SurveyResponse>("/api/survey/response/submit", { method: "POST" }),
  },
};
