import { useState } from "react";

import { AGREEMENT_STATUS } from "../../components/agreement/labels";
import { DocumentArt, PALETTE } from "../../components/illustrations/Illustrations";
import PageHeader from "../../components/layout/PageHeader";
import { Button, ButtonLink, Callout, Card, Dialog, Pill } from "../../components/ui";
import { ROUTES } from "../../config/routes";
import { accommodationStages, dormitoryRules, documents } from "../../data/student";
import { useApi, type ApiState } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Dashboard, StudentAgreement } from "../../types/api";
import type { DocumentItem } from "../../types/domain";
import type { Tone } from "../../types/ui";
import { ROOM_TYPE_LABELS, currentStage } from "../../utils/studentProgress";

const cornerColors: Record<Tone, string> = {
  neutral: PALETTE.sky,
  accent: PALETTE.blue,
  success: PALETTE.mint,
  warning: PALETTE.sun,
  danger: PALETTE.coral,
};

/** The application row shows the student's real progress: room type, current step or the room. */
function applicationItem(item: DocumentItem, data: ApiState<Dashboard>): DocumentItem {
  if (data.loading && !data.data) return { ...item, status: { label: "Loading…", tone: "neutral" } };
  if (data.error || !data.data) return { ...item, status: { label: "Could not load", tone: "danger" } };
  const dashboard = data.data;
  const roomType = dashboard.room_preference.room_type;
  if (dashboard.room) {
    return {
      ...item,
      description: `${ROOM_TYPE_LABELS[roomType ?? "double"]} · room ${dashboard.room.number}, ${dashboard.room.building}`,
      status: { label: "Room assigned", tone: "success" },
    };
  }
  if (!roomType) return { ...item, description: "Choose a room type to start.", status: { label: "Not started", tone: "neutral" } };
  const stage = currentStage(dashboard);
  return {
    ...item,
    description: `${ROOM_TYPE_LABELS[roomType]} · step ${stage + 1} of 4: ${accommodationStages[stage].label}`,
    status: stage >= 2 ? { label: "Waiting for review", tone: "warning" } : { label: "In progress", tone: "accent" },
  };
}

/** Phase 5: the roommate agreement row shows the real status from the API. */
function agreementItem(item: DocumentItem, data: ApiState<StudentAgreement>): DocumentItem {
  if (data.loading && !data.data) return { ...item, status: { label: "Loading…", tone: "neutral" } };
  if (data.error) return { ...item, status: { label: "Could not load", tone: "danger" } };
  const agreement = data.data?.agreement;
  if (!agreement) return item;
  const status = AGREEMENT_STATUS[agreement.status];
  return {
    ...item,
    description: `Version ${agreement.version} · ${agreement.signing.signed} of ${agreement.signing.required} signatures`,
    status: { label: status.label, tone: status.tone },
  };
}

export default function DocumentsPage() {
  const agreement = useApi(api.student.agreement);
  const dashboard = useApi(api.student.dashboard);
  const [rulesOpen, setRulesOpen] = useState(false);

  return (
    <>
      <PageHeader
        eyebrow="Documents"
        title="Your documents"
        description="Your accommodation application, roommate agreement and the dormitory rules."
      />

      <Card padding="none">
        <ul className="divide-y divide-border">
          {documents.map((original) => {
            const document =
              original.id === "agreement"
                ? agreementItem(original, agreement)
                : original.id === "application"
                  ? applicationItem(original, dashboard)
                  : original;
            return (
              <li key={document.id} className="flex flex-wrap items-center gap-x-4 gap-y-3 p-5">
                <span className="grid size-14 shrink-0 place-items-center rounded-full bg-surface-raised">
                  <DocumentArt color={cornerColors[document.status.tone]} className="size-10" />
                </span>
                <div className="min-w-0 flex-1 basis-56">
                  <p className="font-semibold">{document.title}</p>
                  <p className="mt-0.5 text-sm text-muted">{document.description}</p>
                </div>
                <Pill tone={document.status.tone}>{document.status.label}</Pill>
                {document.id === "agreement" ? (
                  agreement.data?.agreement ? (
                    <ButtonLink to={ROUTES.student.agreement} variant="secondary" size="sm">
                      Open
                    </ButtonLink>
                  ) : (
                    <Button variant="outline" size="sm" disabled>
                      Open
                    </Button>
                  )
                ) : document.id === "application" ? (
                  <ButtonLink to={ROUTES.student.accommodation} variant="secondary" size="sm">
                    Open
                  </ButtonLink>
                ) : (
                  <Button variant="secondary" size="sm" onClick={() => setRulesOpen(true)}>
                    Open
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      </Card>

      <Callout className="mt-5">
        The roommate agreement appears when the Housing Office approves your roommate group. Every roommate signs it on
        this site.
      </Callout>

      <Dialog open={rulesOpen} title="KBTU dormitory rules (short version)" onClose={() => setRulesOpen(false)}>
        <div className="grid gap-3 text-sm">
          <ul className="grid list-disc gap-2 pl-5">
            {dormitoryRules.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
          <p className="text-muted">
            The full rules are given by the KBTU Housing Office at move-in. They always come first: the roommate
            agreement cannot change them.
          </p>
        </div>
      </Dialog>
    </>
  );
}
