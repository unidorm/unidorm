/** Shapes returned by the UniDorm API (backend/app/schemas). Keep in sync with the backend. */

export type UserRole = "student" | "housing_manager";
export type RoomType = "single" | "double" | "triple" | "quad";
/** Rooms are shared only by students of the same gender. */
export type Gender = "female" | "male";

export interface User {
  id: number;
  full_name: string;
  email: string;
  role: UserRole;
  room_preference: RoomType | null;
  gender: Gender | null;
  created_at: string;
}

export interface AuthResponse {
  token: string;
  token_type: "bearer";
  expires_at: string;
  user: User;
}

export interface RoomPreference {
  room_type: RoomType | null;
  updated_at: string | null;
  /** False once the questionnaire is submitted. */
  can_change: boolean;
}

export type SurveyState = "not_needed" | "not_started" | "in_progress" | "submitted";

export interface Dashboard {
  user: User;
  room_preference: RoomPreference;
  /** Needed for matching; locked once the student is in a roommate group. */
  gender: { gender: Gender | null; can_change: boolean };
  /** The room the Housing Office placed the student in (shared or single). */
  room: (RoomRef & { assigned_at: string }) | null;
  /** Phase 3: whether an approved room exists yet. */
  matching: { state: MatchingState; approved_at: string | null };
  survey: { state: SurveyState; answered: number; total: number; submitted_at: string | null };
}

export type AnswerType = "single_choice" | "multiple_choice";

export interface SurveyOption {
  id: number;
  label: string;
  value: number;
}

export interface SurveyQuestion {
  id: number;
  code: string;
  text: string;
  answer_type: AnswerType;
  is_required: boolean;
  options: SurveyOption[];
}

export interface SurveyCategory {
  id: string;
  title: string;
  description: string;
  weight: number;
  questions: SurveyQuestion[];
}

export interface SurveyStructure {
  categories: SurveyCategory[];
  total_questions: number;
}

/** Question id (as a string key in JSON) -> chosen option ids. */
export type AnswerMap = Record<string, number[]>;

export interface SurveyResponse {
  status: "draft" | "submitted" | null;
  answers: AnswerMap;
  answered: number;
  total: number;
  updated_at: string | null;
  submitted_at: string | null;
}

// --- Phase 3: matching -----------------------------------------------------------------------

export type CompatibilityLevel = "High" | "Medium" | "Low";
export type MatchingState = "not_needed" | "no_questionnaire" | "waiting" | "matched";
export type GroupStatus = "proposed" | "approved" | "rejected";

export interface StudentRef {
  id: number;
  full_name: string;
}

export interface RuleScore {
  key: string;
  label: string;
  weight: number;
  score: number;
  missing: boolean;
}

export interface CategoryScore {
  category: string;
  title: string;
  /** Percent of the overall score (25, 20, 20, 20, 15). */
  weight: number;
  score: number;
  rules: RuleScore[];
  missing_questions: string[];
}

export interface AnswerRow {
  code: string;
  category: string;
  question: string;
  answer_1: string | null;
  answer_2: string | null;
  steps_apart: number | null;
}

export interface PairResult {
  student_1: StudentRef;
  student_2: StudentRef;
  overall_score: number;
  compatibility_level: CompatibilityLevel;
  category_scores: Record<string, number>;
  categories: CategoryScore[];
  complete: boolean;
  missing_questions: string[];
  answers: AnswerRow[] | null;
}

export interface PairScore {
  student_1: StudentRef;
  student_2: StudentRef;
  overall_score: number;
  compatibility_level: CompatibilityLevel;
}

export interface GroupResult {
  members: StudentRef[];
  room_score: number;
  compatibility_level: CompatibilityLevel;
  average_pairs: number;
  worst_pair: number;
  worst_pair_students: StudentRef[];
  pair_scores: PairScore[];
  complete: boolean;
}

export interface GroupDetail extends GroupResult {
  pairs: PairResult[];
}

export interface RoommateGroup {
  id: number;
  run_id: number;
  room_type: RoomType;
  status: GroupStatus;
  created_at: string;
  decided_at: string | null;
  decided_by: string | null;
}

export interface RoommateGroupSummary extends RoommateGroup {
  result: GroupResult;
}

export type RoommateGroupDetail = RoommateGroup & GroupDetail;

export interface EligibleStudent {
  id: number;
  full_name: string;
  email: string;
  gender: Gender;
  room_type: RoomType;
  submitted_at: string | null;
  match_status: "waiting" | "proposed" | "approved";
  group_id: number | null;
}

export interface MatchingOverview {
  students: EligibleStudent[];
  proposed: RoommateGroupSummary[];
  approved: RoommateGroupSummary[];
  last_run: {
    id: number;
    created_at: string;
    started_by: string | null;
    eligible_count: number;
    proposed_count: number;
  } | null;
  waiting_for_questionnaire: number;
}

export interface StudentMatching {
  state: MatchingState;
  room_type: RoomType | null;
  approved_at: string | null;
  /** Phase 4: the room the Housing Office placed the group in. */
  room: { building: string; number: string; floor: number | null } | null;
  group: GroupResult | null;
  /** The student compared with each roommate; the student is always student_1. */
  pairs: PairResult[];
}

// --- Phase 4: Housing Manager Portal -----------------------------------------------------------

export interface ManagerDashboardStats {
  total_rooms: number;
  total_capacity: number;
  occupied_rooms: number;
  full_rooms: number;
  available_places: number;
  total_students: number;
  questionnaires_submitted: number;
  assigned_students: number;
  students_without_group: number;
  pending_groups: number;
  approved_groups: number;
  approved_without_room: number;
  pending_groups_with_high_flags: number;
}

export type RoomStatus = "available" | "partially_occupied" | "full";

export interface RoomRef {
  id: number;
  building: string;
  number: string;
  floor: number | null;
}

export interface Room extends RoomRef {
  capacity: number;
  room_type: RoomType;
  occupants_count: number;
  available_places: number;
  status: RoomStatus;
  /** Proposed groups of this room type that would fit into the free places. */
  fitting_groups: number;
}

export interface RoomOption extends Room {
  fits: boolean;
  reason: string | null;
}

export interface RoomInput {
  building: string;
  number: string;
  floor: number | null;
  capacity: number;
}

export interface GroupCategory {
  category: string;
  title: string;
  weight: number;
  score: number;
  level: CompatibilityLevel;
  weakest_pair: number;
}

export type Severity = "high" | "medium";

export interface RedFlag {
  student_1: StudentRef;
  student_2: StudentRef;
  category: string;
  category_title: string;
  rule: string;
  title: string;
  explanation: string;
  severity: Severity;
  rule_score: number;
  evidence: { code: string; question: string; answer_1: string | null; answer_2: string | null }[];
}

export interface GroupRedFlag extends RedFlag {
  group_id: number;
  group_status: GroupStatus;
}

export interface RedFlagCounts {
  high: number;
  medium: number;
}

export interface ManagerGroup extends RoommateGroup {
  modified_at: string | null;
  modified_by: string | null;
  room: RoomRef | null;
  result: GroupResult;
  categories: GroupCategory[];
  red_flag_counts: RedFlagCounts;
}

export interface ManagerGroupDetail extends ManagerGroup {
  pairs: PairResult[];
  red_flags: RedFlag[];
}

export interface RoomDetail extends Room {
  /** group_id is null for a single room given directly to one student. */
  occupants: { id: number; full_name: string; email: string; group_id: number | null; assigned_at: string }[];
  groups: ManagerGroup[];
  suggested_groups: ManagerGroup[];
}

export type StudentStatus =
  | "single_room"
  | "no_room_type"
  | "no_questionnaire"
  | "waiting"
  | "proposed"
  | "approved"
  | "assigned";

export interface ManagerStudent {
  id: number;
  full_name: string;
  email: string;
  gender: Gender | null;
  room_preference: RoomType | null;
  questionnaire: "not_started" | "draft" | "submitted";
  status: StudentStatus;
  group: {
    id: number;
    status: GroupStatus;
    room_type: RoomType;
    members: StudentRef[];
    room_score: number;
    compatibility_level: CompatibilityLevel;
  } | null;
  room: RoomRef | null;
}

export interface StudentFilters {
  q?: string;
  status?: StudentStatus | "";
  room_id?: number | "";
  room_type?: RoomType | "";
}

export interface GroupPreview {
  result: GroupResult;
  categories: GroupCategory[];
  pairs: PairResult[];
  red_flags: RedFlag[];
  red_flag_counts: RedFlagCounts;
  errors: string[];
  warnings: string[];
}

// --- Phase 5: Roommate Agreement ---------------------------------------------------------------

export type AgreementStatus = "draft" | "pending_signatures" | "partially_signed" | "fully_signed" | "cancelled";
/** How a term was made. Generated terms are proposals until every roommate signs. */
export type TermOrigin = "matched" | "compromise" | "standard" | "edited" | "custom";

export interface TermBasis {
  code: string;
  question: string;
  answers: string[];
}

export interface AgreementTerm {
  id: string;
  label: string;
  text: string;
  origin: TermOrigin;
  needs_discussion: boolean;
  basis: TermBasis[];
  custom: boolean;
  edited_by: string | null;
  edited_at: string | null;
}

export interface AgreementSection {
  id: string;
  title: string;
  note: string | null;
  compatibility_score: number | null;
  compatibility_level: CompatibilityLevel | null;
  terms: AgreementTerm[];
}

export interface AgreementParticipant {
  id: number;
  full_name: string;
  is_you: boolean;
  signed: boolean;
  signed_at: string | null;
  signed_older_version: number | null;
}

export interface SigningStatus {
  agreement_id: number;
  status: AgreementStatus;
  version: number;
  required: number;
  signed: number;
  all_signed: boolean;
  can_sign: boolean;
  participants: AgreementParticipant[];
  fully_signed_at: string | null;
}

export interface AgreementVersion {
  version: number;
  created_at: string;
  created_by: string | null;
  change_summary: string;
  content_hash: string;
}

export interface AgreementSignature {
  student_id: number;
  full_name: string;
  agreement_version: number;
  signed_at: string;
  content_hash: string;
  current: boolean;
}

export interface Agreement {
  id: number;
  title: string;
  group_id: number;
  room_type: RoomType;
  group_approved_at: string | null;
  room: RoomRef | null;
  status: AgreementStatus;
  version: number;
  created_at: string;
  updated_at: string;
  updated_by: string | null;
  fully_signed_at: string | null;
  cancelled_at: string | null;
  cancel_reason: string | null;
  content_hash: string;
  compatibility_score: number | null;
  compatibility_level: CompatibilityLevel | null;
  sections: AgreementSection[];
  signing: SigningStatus;
  can_edit: boolean;
  you_signed: boolean;
  versions: AgreementVersion[];
  signatures: AgreementSignature[];
}

export interface StudentAgreement {
  state: "not_matched" | "single_room" | "available";
  agreement: Agreement | null;
}

export interface AgreementUpdate {
  version: number;
  sections: { id: string; terms: { id: string | null; label: string; text: string }[] }[];
}

export interface ManagerAgreement {
  id: number;
  group_id: number;
  room: RoomRef | null;
  status: AgreementStatus;
  version: number;
  required: number;
  signed: number;
  members: string[];
  created_at: string;
  updated_at: string;
  fully_signed_at: string | null;
  cancelled_at: string | null;
  cancel_reason: string | null;
}

export interface GroupAgreement {
  group_id: number;
  group_status: string;
  agreement: Agreement | null;
  history: ManagerAgreement[];
}

// --- Phase 6: Feedback surveys and relocation requests -------------------------------------------

export type FeedbackRatingId = "overall" | "roommates" | "cleanliness" | "quiet" | "matching";
export type FeedbackRatings = Record<FeedbackRatingId, number>;

export interface FeedbackQuestion {
  id: FeedbackRatingId;
  text: string;
}

export interface StudentFeedbackRound {
  key: string;
  title: string;
  timing: string;
  is_open: boolean;
  submitted_at: string | null;
  ratings: FeedbackRatings | null;
  comment: string | null;
}

export interface StudentFeedback {
  /** Only students who live in a room can answer. */
  placed: boolean;
  room: RoomRef | null;
  questions: FeedbackQuestion[];
  rounds: StudentFeedbackRound[];
}

export interface ManagerFeedbackRound {
  key: string;
  title: string;
  timing: string;
  is_open: boolean;
  opened_at: string | null;
  closed_at: string | null;
  responses: number;
  placed_students: number;
  averages: Array<{ id: FeedbackRatingId; text: string; average: number | null }>;
  /** Anonymous: no names, no rooms. */
  comments: Array<{ text: string; submitted_at: string }>;
}

export type RelocationStatus = "pending" | "approved" | "rejected" | "cancelled";
export type RelocationReason =
  | "roommate_conflict"
  | "noise"
  | "cleanliness"
  | "schedule"
  | "health"
  | "room_condition"
  | "other";

export interface Relocation {
  id: number;
  reason: RelocationReason;
  reason_label: string;
  details: string;
  preferred: string | null;
  status: RelocationStatus;
  room: RoomRef | null;
  manager_comment: string | null;
  created_at: string;
  decided_at: string | null;
}

export interface StudentRelocations {
  placed: boolean;
  room: RoomRef | null;
  can_request: boolean;
  requests: Relocation[];
}

export interface RelocationInput {
  reason: RelocationReason;
  details: string;
  preferred: string | null;
}

export interface ManagerRelocation extends Relocation {
  student_id: number;
  student_name: string;
  student_email: string;
  group_id: number | null;
  current_room: RoomRef | null;
  decided_by: string | null;
}
