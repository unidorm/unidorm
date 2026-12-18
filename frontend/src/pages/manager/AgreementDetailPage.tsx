import { useCallback } from "react";
import { useParams } from "react-router-dom";

import AgreementDocument from "../../components/agreement/AgreementDocument";
import AgreementOverview from "../../components/agreement/AgreementOverview";
import VersionHistory from "../../components/agreement/VersionHistory";
import PageHeader from "../../components/layout/PageHeader";
import { ButtonLink, Callout, ErrorState, Icon, LoadingState } from "../../components/ui";
import { ROUTES } from "../../config/routes";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";

/** Read-only view of one agreement for the Housing Office. Only the students edit and sign. */
export default function AgreementDetailPage() {
  const agreementId = Number(useParams().agreementId);
  const load = useCallback((signal: AbortSignal) => api.manager.agreement(agreementId, signal), [agreementId]);
  const { data, error, loading, reload } = useApi(load);

  if (loading && !data) return <LoadingState label="Loading the agreement…" />;
  if (error || !data) return <ErrorState error={error} onRetry={reload} title="Could not load this agreement" />;

  return (
    <>
      <ButtonLink to={ROUTES.manager.agreements} variant="outline" size="sm" className="mb-4">
        <Icon name="arrowLeft" size={16} />
        All agreements
      </ButtonLink>
      <PageHeader
        eyebrow={`Roommate agreement #${data.id} · group #${data.group_id}`}
        title={data.signing.participants.map((p) => p.full_name).join(", ")}
      />
      {data.cancel_reason && (
        <Callout tone="warning" title="Cancelled" className="mb-6">
          {data.cancel_reason}
        </Callout>
      )}
      <AgreementOverview agreement={data} />
      <Callout className="mb-6">
        Only the students of this group can change and sign the agreement. You see the same text they see.
      </Callout>
      <AgreementDocument sections={data.sections} />
      <div className="mt-6">
        <VersionHistory agreement={data} />
      </div>
    </>
  );
}
