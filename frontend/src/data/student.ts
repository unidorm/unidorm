import type {
  DocumentItem,
  HelpTopic,
  RoomTypeOption,
  Stage,
} from "../types/domain";

/** Fixed text for the student portal. Everything about the signed-in student comes from the API. */

/** The four accommodation stages from the prototype. */
export const accommodationStages: Stage[] = [
  { id: "room-type", label: "Room type" },
  { id: "habits-survey", label: "Habits survey" },
  { id: "manager-review", label: "Manager review" },
  { id: "room-agreement", label: "Room & agreement" },
];

/** Text and picture for each accommodation stage, shown in "How it works" (same order as the stages). */
export const howItWorks: Array<{ stageId: string; art: "room" | "survey" | "review" | "agreement"; text: string }> = [
  { stageId: "room-type", art: "room", text: "Choose a single room, or a shared room for 2, 3 or 4 students." },
  { stageId: "habits-survey", art: "survey", text: "Answer 15 questions about sleep, noise, cleanliness, visitors and study." },
  { stageId: "manager-review", art: "review", text: "The housing manager checks the scores and makes the final decision." },
  { stageId: "room-agreement", art: "agreement", text: "See your room and sign a roommate agreement made from your answers." },
];

export const roomTypeOptions: RoomTypeOption[] = [
  { id: "single", capacity: 1, title: "Single room", note: "Live alone. No survey needed." },
  { id: "double", capacity: 2, title: "2-person room", note: "Habits survey, then a pair score." },
  { id: "triple", capacity: 3, title: "3-person room", note: "Habits survey, then a room score." },
  { id: "quad", capacity: 4, title: "4-person room", note: "Habits survey, then a room score." },
];

export const surveyDataUse: string[] = [
  "Only your survey answers are used for the score. No medical, social or priority data.",
  "A rule-based score compares you with possible roommates in five areas.",
  "The housing manager makes the final decision, not the system.",
  "Your roommates see your habits, not your personal data.",
];

export const dormRulesNote =
  "Shared rooms in Jastar City hold 2, 3 or 4 students. Students who ask to live alone skip the habits survey. " +
  "Smoking, alcohol and pets are covered by dorm rules, not by this survey. Rooms are always shared by students of the same gender.";

export const documents: DocumentItem[] = [
  {
    id: "application",
    title: "Accommodation application",
    description: "Jastar City · academic year 2026/27",
    status: { label: "Not started", tone: "neutral" },
  },
  {
    id: "agreement",
    title: "Roommate agreement",
    description: "Created from your survey answers after the housing manager confirms your room.",
    status: { label: "Not available", tone: "neutral" },
  },
  {
    id: "rules",
    title: "KBTU dormitory rules",
    description: "Always come first. The roommate agreement cannot change them.",
    status: { label: "Fixed text", tone: "success" },
  },
];

/** Shown on the Help page. Put the pilot team's email or Telegram here, e.g. "unidorm@kbtu.kz, Telegram @unidorm". */
export const housingContact = "Housing Manager, +7 777 777 6767";

/** Short version of the dormitory rules shown on the Documents page; the Housing Office gives the full text. */
export const dormitoryRules: string[] = [
  "Rooms are shared only by students of the same gender.",
  "Smoking, alcohol and pets are not allowed in the dormitory.",
  "Guests may visit only at the times set by the Housing Office and must leave the building on time.",
  "Keep quiet hours at night so that everyone can sleep and study.",
  "Keep your room and shared spaces clean; damage to dormitory property is paid by the student.",
  "Moving to another room is possible only with the Housing Office's approval (use Relocation request on My room).",
];

export const helpTopics: HelpTopic[] = [
  {
    id: "how-it-works",
    title: "How accommodation works",
    description: "Four stages: room type, habits survey, manager review, then your room and agreement.",
  },
  {
    id: "survey",
    title: "The habits survey",
    description: "15 short questions about sleep, noise, cleanliness, visitors and study. There are no wrong answers.",
  },
  {
    id: "score",
    title: "Compatibility score",
    description: "A fixed set of rules compares answers. The same answers always give the same score.",
  },
  {
    id: "agreement",
    title: "Roommate agreement",
    description: "Filled from your answers. You can change any line before you sign, and both roommates must sign.",
  },
  {
    id: "rules",
    title: "Dormitory rules",
    description: "Smoking, alcohol and pets are covered by KBTU dormitory rules, not by the survey. Roommates are always of the same gender.",
  },
];
