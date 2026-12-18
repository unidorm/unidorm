import { useEffect, useState } from "react";

import AgreementDocument from "../../components/agreement/AgreementDocument";
import AgreementOverview from "../../components/agreement/AgreementOverview";
import { sameContent, toUpdate } from "../../components/agreement/labels";
import VersionHistory from "../../components/agreement/VersionHistory";
import { Mascot } from "../../components/illustrations/Mascot";
import PageHeader from "../../components/layout/PageHeader";
import { Button, ButtonLink, Card, Dialog, ErrorState, FormMessage, Icon, LoadingState } from "../../components/ui";
import { ROUTES } from "../../config/routes";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import { ApiError, errorMessage } from "../../services/apiClient";
import type { Agreement, AgreementSection, StudentAgreement } from "../../types/api";
import { formatDate } from "../../utils/studentProgress";

const CONFIRM_TEXT = "I have read and agree to all terms of this Roommate Agreement.";

type Message = { tone: "success" | "danger" | "info"; text: string } | null;

export default function AgreementPage() {
  const { data, error, loading, reload, setData } = useApi(api.student.agreement);
  const agreement = data?.agreement ?? null;

  const [draft, setDraft] = useState<AgreementSection[] | null>(null);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [signing, setSigning] = useState(false);
  const [message, setMessage] = useState<Message>(null);

  const dirty = Boolean(agreement && draft && !sameContent(draft, agreement.sections));
  const hasEmpty = Boolean(draft?.some((s) => s.terms.some((t) => !t.text.trim() || !t.label.trim())));

  // Warn before leaving the page with unsaved changes.
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  if (loading && !data) return <LoadingState label="Loading your roommate agreement…" />;
  if (error || !data) return <ErrorState error={error} onRetry={reload} title="Could not load your roommate agreement" />;

  if (data.state !== "available" || !agreement) return <NotAvailable state={data.state} />;

  const replace = (next: Agreement) => {
    setData({ state: "available", agreement: next } satisfies StudentAgreement);
    setDraft(null);
    setEditing(false);
    setConfirmed(false);
  };

  /** A conflict means a roommate changed or signed it meanwhile: show the latest version. */
  const handleError = (reason: unknown) => {
    setMessage({ tone: "danger", text: errorMessage(reason) });
    if (reason instanceof ApiError && (reason.status === 409 || reason.status === 403)) {
      setDraft(null);
      setEditing(false);
      setConfirmed(false);
      reload();
    }
  };

  const save = async () => {
    if (!draft) return;
    setSaving(true);
    setMessage(null);
    try {
      const saved = await api.student.saveAgreement(toUpdate(agreement.version, draft));
      replace(saved);
      setMessage({
        tone: "success",
        text:
          saved.version > agreement.version
            ? `Saved as version ${saved.version}. Your roommates see the new text, and everyone needs to sign this version.`
            : "Nothing changed.",
      });
    } catch (reason) {
      handleError(reason);
    } finally {
      setSaving(false);
    }
  };

  const discard = () => {
    setDraft(null);
    setEditing(false);
    setMessage(null);
  };

  const sign = async () => {
    setSigning(true);
    setMessage(null);
    try {
      const signed = await api.student.signAgreement(agreement.version, confirmed);
      replace(signed);
      setDialogOpen(false);
      setMessage({
        tone: "success",
        text:
          signed.status === "fully_signed"
            ? "Everyone has signed. Your Roommate Agreement is complete."
            : `You signed version ${signed.version}. We are waiting for your roommates' signatures.`,
      });
    } catch (reason) {
      setDialogOpen(false);
      handleError(reason);
    } finally {
      setSigning(false);
    }
  };

  const shown = draft ?? agreement.sections;
  const canSign = agreement.signing.can_sign && !agreement.you_signed;
  const others = agreement.signing.participants.filter((p) => !p.is_you && p.signed);

  return (
    <>
      <ButtonLink to={ROUTES.student.documents} variant="outline" size="sm" className="mb-4">
        <Icon name="arrowLeft" size={16} />
        Documents
      </ButtonLink>
      <PageHeader
        eyebrow="Documents · Roommate agreement"
        title="Your roommate agreement"
        description="Proposed from your questionnaire answers. Read it with your roommates, change what you need, and sign it. It is complete when everyone signs the same version."
        actions={
          agreement.can_edit && !editing ? (
            <Button variant="secondary" onClick={() => {
              setEditing(true);
              setDraft(structuredClone(agreement.sections));
              setMessage(null);
            }}>
              <Icon name="edit" size={18} />
              Edit terms
            </Button>
          ) : undefined
        }
      />

      {message && (
        <div className="mb-6">
          <FormMessage tone={message.tone}>{message.text}</FormMessage>
        </div>
      )}

      {agreement.status === "fully_signed" && (
        <div className="mb-6 flex flex-wrap items-center gap-4 rounded-card bg-success/10 p-5">
          <Mascot mood="happy" className="size-16" />
          <div className="min-w-0 flex-1 basis-64">
            <p className="font-display text-lg font-semibold text-success">Agreement complete</p>
            <p className="text-sm text-muted">
              All {agreement.signing.required} roommates signed version {agreement.version} (completed on{" "}
              {formatDate(agreement.fully_signed_at)}). The agreement is locked; contact the Housing Office if it needs to
              change.
            </p>
          </div>
        </div>
      )}

      <AgreementOverview agreement={agreement} />

      {editing && (
        <div className="sticky top-2 z-10 mb-6 flex flex-wrap items-center gap-3 rounded-card bg-surface p-4 shadow-lg ring-1 ring-border">
          <p className="min-w-0 flex-1 basis-64 text-sm">
            {dirty ? (
              <span className="font-semibold text-warning">You have unsaved changes.</span>
            ) : (
              <span className="text-muted">Edit any term, or add your own rules. Names and the room cannot be changed.</span>
            )}{" "}
            {agreement.signing.signed > 0 && (
              <span className="text-muted">
                Saving creates version {agreement.version + 1}: the {agreement.signing.signed} signature(s) on version{" "}
                {agreement.version} will no longer count and everyone signs again.
              </span>
            )}
          </p>
          <Button variant="outline" onClick={discard} disabled={saving}>
            {dirty ? "Discard changes" : "Cancel"}
          </Button>
          <Button onClick={save} loading={saving} disabled={!dirty || hasEmpty}>
            <Icon name="check" size={18} />
            Save Changes
          </Button>
        </div>
      )}

      <AgreementDocument
        sections={shown}
        saved={editing ? agreement.sections : undefined}
        editing={editing}
        onChange={setDraft}
      />

      <Card className="mt-6" title="Sign the agreement" description={`You are signing version ${agreement.version}.`}>
        {agreement.status === "draft" && (
          <p className="text-sm text-muted">Signing opens when the Housing Office assigns your room.</p>
        )}
        {agreement.you_signed && agreement.status !== "fully_signed" && (
          <p className="text-sm text-muted">
            You signed version {agreement.version}. Waiting for{" "}
            {agreement.signing.participants.filter((p) => !p.signed).map((p) => p.full_name).join(", ")}.
          </p>
        )}
        {agreement.status === "fully_signed" && (
          <p className="text-sm text-muted">Everyone has signed version {agreement.version}.</p>
        )}
        {canSign && (
          <div className="flex flex-col gap-4">
            {others.length > 0 && (
              <p className="text-sm text-muted">
                {others.map((p) => p.full_name).join(", ")} already signed this version.
              </p>
            )}
            <label className="flex cursor-pointer items-start gap-3 text-sm font-semibold">
              <input
                type="checkbox"
                className="mt-0.5 size-5 accent-[var(--color-accent)]"
                checked={confirmed}
                disabled={dirty || editing}
                onChange={(event) => setConfirmed(event.target.checked)}
              />
              {CONFIRM_TEXT}
            </label>
            {(dirty || editing) && (
              <p className="text-sm text-warning">Save or discard your changes before signing.</p>
            )}
            <div>
              <Button onClick={() => setDialogOpen(true)} disabled={!confirmed || dirty || editing}>
                <Icon name="check" size={18} />
                Sign Agreement
              </Button>
            </div>
          </div>
        )}
      </Card>

      <div className="mt-6">
        <VersionHistory agreement={agreement} />
      </div>

      <Dialog
        open={dialogOpen}
        title={`Sign version ${agreement.version}?`}
        confirmLabel="Yes, sign this version"
        busy={signing}
        confirmDisabled={!confirmed}
        onConfirm={sign}
        onClose={() => setDialogOpen(false)}
      >
        <p>
          You are signing <strong>version {agreement.version}</strong> of the Roommate Agreement, exactly as it is shown on
          this page. Your signature is saved with today's date and only counts for this version.
        </p>
        <p className="mt-2">
          If anyone changes the agreement later, a new version is created and all roommates, you included, must sign
          again.
        </p>
      </Dialog>
    </>
  );
}

function NotAvailable({ state }: { state: StudentAgreement["state"] }) {
  const single = state === "single_room";
  return (
    <>
      <PageHeader eyebrow="Documents · Roommate agreement" title="Your roommate agreement" />
      <div className="flex flex-col items-center gap-4 rounded-card bg-surface px-6 py-12 text-center">
        <Mascot mood={single ? "sleepy" : "think"} className="size-28 animate-bob" />
        <h2 className="font-display text-xl font-semibold">
          {single ? "No roommate agreement for a single room" : "Not available yet"}
        </h2>
        <p className="max-w-md text-sm leading-relaxed text-muted">
          {single
            ? "You asked to live alone, so there is no one to make an agreement with."
            : "The agreement is created when the Housing Office approves your roommate group. You and your roommates will then review and sign it here."}
        </p>
        <ButtonLink to={single ? ROUTES.student.home : ROUTES.student.matchingResults} variant="outline">
          {single ? "Back to dashboard" : "See your matching status"}
        </ButtonLink>
      </div>
    </>
  );
}
