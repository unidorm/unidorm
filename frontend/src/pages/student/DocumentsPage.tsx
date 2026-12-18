import { AGREEMENT_STATUS } from "../../components/agreement/labels";
import { DocumentArt, PALETTE } from "../../components/illustrations/Illustrations";
import PageHeader from "../../components/layout/PageHeader";
import { Button, ButtonLink, Callout, Card, Pill } from "../../components/ui";
import { ROUTES } from "../../config/routes";
import { useApi, type ApiState } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { StudentAgreement } from "../../types/api";
import type { DocumentItem } from "../../types/domain";
import type { Tone } from "../../types/ui";

const cornerColors: Record<Tone, string> = {
  neutral: PALETTE.sky,
  accent: PALETTE.blue,
  success: PALETTE.mint,
  warning: PALETTE.sun,
  danger: PALETTE.coral,
};
import { documents } from "../../data/student";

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
  return (
    <>
      <PageHeader
        eyebrow="Documents"
        title="Your documents"
        description="Accommodation documents and agreements, with their current status."
        sampleData
      />

      <Card padding="none">
        <ul className="divide-y divide-border">
          {documents.map((original) => {
            const isAgreement = original.id === "agreement";
            const document = isAgreement ? agreementItem(original, agreement) : original;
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
              {isAgreement && agreement.data?.agreement ? (
                <ButtonLink to={ROUTES.student.agreement} variant="secondary" size="sm">
                  Open
                </ButtonLink>
              ) : (
                <Button variant="outline" size="sm" disabled>
                  Open
                </Button>
              )}
            </li>
            );
          })}
        </ul>
      </Card>

      <Callout className="mt-5">
        The roommate agreement is live: it appears when the Housing Office approves your roommate group. The other
        document statuses are still placeholders.
      </Callout>
    </>
  );
}
