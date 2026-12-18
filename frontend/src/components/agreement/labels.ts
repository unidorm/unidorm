import { ROUTES } from "../../config/routes";
import type { AgreementSection, AgreementStatus, AgreementUpdate, TermOrigin } from "../../types/api";
import type { Tone } from "../../types/ui";

export const AGREEMENT_STATUS: Record<AgreementStatus, { label: string; tone: Tone; text: string }> = {
  draft: {
    label: "Draft",
    tone: "neutral",
    text: "You can read and edit the agreement. Signing opens when the Housing Office assigns your room.",
  },
  pending_signatures: {
    label: "Pending signatures",
    tone: "warning",
    text: "Nobody has signed the current version yet.",
  },
  partially_signed: {
    label: "Partially signed",
    tone: "accent",
    text: "Some roommates have signed the current version. It is complete when everyone signs it.",
  },
  fully_signed: {
    label: "Fully signed",
    tone: "success",
    text: "Every roommate signed the same version. The agreement is now locked.",
  },
  cancelled: {
    label: "Cancelled",
    tone: "danger",
    text: "This agreement was closed by the Housing Office.",
  },
};

export const TERM_ORIGIN: Record<TermOrigin, { label: string; tone: Tone; hint: string }> = {
  matched: {
    label: "From your answers",
    tone: "success",
    hint: "Proposed from questionnaire answers that are close to each other.",
  },
  compromise: {
    label: "Discuss together",
    tone: "warning",
    hint: "Your answers differ, so this is a neutral middle proposal. Agree on it together and change it if needed.",
  },
  standard: { label: "Standard term", tone: "neutral", hint: "A usual dormitory term. You can change it together." },
  edited: { label: "Edited", tone: "accent", hint: "Changed by a roommate." },
  custom: { label: "Custom rule", tone: "accent", hint: "Added by a roommate." },
};

export const agreementPath = (id: number) => ROUTES.manager.agreementDetail.replace(":agreementId", String(id));

/** The request body for saving: only what students may change (term labels and texts). */
export function toUpdate(version: number, sections: AgreementSection[]): AgreementUpdate {
  return {
    version,
    sections: sections.map((section) => ({
      id: section.id,
      terms: section.terms.map((term) => ({
        id: term.id.startsWith("new-") ? null : term.id,
        label: term.label.trim(),
        text: term.text.trim(),
      })),
    })),
  };
}

/** True when the editable content differs (ignores spaces at the ends, like the backend). */
export function sameContent(a: AgreementSection[], b: AgreementSection[]): boolean {
  return JSON.stringify(toUpdate(0, a)) === JSON.stringify(toUpdate(0, b));
}
