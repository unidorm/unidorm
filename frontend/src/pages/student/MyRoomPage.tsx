import { useState } from "react";

import RatingInput from "../../components/feedback/RatingInput";
import {
  RELOCATION_REASONS,
  RELOCATION_STATUS,
  RATING_LABELS,
  roomLabel,
  textareaClass,
} from "../../components/feedback/labels";
import PageHeader from "../../components/layout/PageHeader";
import { Button, ButtonLink, Callout, Card, ErrorState, FormMessage, Input, LoadingState, Pill, Select } from "../../components/ui";
import { ROUTES } from "../../config/routes";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import { errorMessage } from "../../services/apiClient";
import type {
  FeedbackQuestion,
  FeedbackRatingId,
  FeedbackRatings,
  RelocationReason,
  StudentFeedback,
  StudentFeedbackRound,
  StudentRelocations,
} from "../../types/api";
import { formatDate } from "../../utils/studentProgress";

/** Phase 6: life in the room after move-in — feedback surveys and relocation requests. */
export default function MyRoomPage() {
  const feedback = useApi(api.student.feedback);
  const relocations = useApi(api.student.relocations);

  if ((feedback.loading && !feedback.data) || (relocations.loading && !relocations.data)) {
    return <LoadingState label="Loading your room…" />;
  }
  if (feedback.error || !feedback.data) {
    return <ErrorState error={feedback.error} onRetry={feedback.reload} title="Could not load your room" />;
  }
  if (relocations.error || !relocations.data) {
    return <ErrorState error={relocations.error} onRetry={relocations.reload} title="Could not load your room" />;
  }

  const placed = feedback.data.placed;
  return (
    <>
      <PageHeader
        eyebrow="Student portal · Jastar City"
        title="My room"
        description="Tell the Housing Office how life in your room is going, or ask to move to another room."
      />

      {!placed ? (
        <Card title="You do not live in a room yet">
          <p className="text-sm text-muted">
            Feedback surveys and relocation requests open after the Housing Office places you in a room. Follow your
            application on the Home page.
          </p>
          <div className="mt-5">
            <ButtonLink to={ROUTES.student.home} variant="secondary">
              Go to Home
            </ButtonLink>
          </div>
        </Card>
      ) : (
        <div className="grid gap-6">
          <Card variant="sunken" eyebrow="Your room" title={roomLabel(feedback.data.room)} />
          <FeedbackSection data={feedback.data} onSaved={feedback.setData} />
          <RelocationSection data={relocations.data} onSaved={relocations.setData} />
        </div>
      )}
    </>
  );
}

// --- Feedback ------------------------------------------------------------------------------------

function FeedbackSection({ data, onSaved }: { data: StudentFeedback; onSaved: (value: StudentFeedback) => void }) {
  return (
    <Card
      title="Feedback surveys"
      description="Anonymous: the Housing Office sees only averages and comments, never who wrote them."
    >
      <div className="grid gap-4">
        {data.rounds.map((round) => (
          <FeedbackRoundCard key={round.key} round={round} questions={data.questions} onSaved={onSaved} />
        ))}
      </div>
    </Card>
  );
}

function FeedbackRoundCard({
  round,
  questions,
  onSaved,
}: {
  round: StudentFeedbackRound;
  questions: FeedbackQuestion[];
  onSaved: (value: StudentFeedback) => void;
}) {
  const [open, setOpen] = useState(false);
  const [ratings, setRatings] = useState<Partial<FeedbackRatings>>({});
  const [comment, setComment] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const complete = questions.every((question) => ratings[question.id] !== undefined);
  const status = round.submitted_at
    ? { label: "Answered", tone: "success" as const }
    : round.is_open
      ? { label: "Open", tone: "accent" as const }
      : { label: "Not open", tone: "neutral" as const };

  const submit = async () => {
    setError(null);
    setSaving(true);
    try {
      onSaved(await api.student.answerFeedback(round.key, ratings as FeedbackRatings, comment.trim()));
      setOpen(false);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="rounded-card bg-surface-sunken p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">{round.timing}</p>
          <h3 className="mt-1 font-display text-lg font-semibold">{round.title}</h3>
        </div>
        <Pill tone={status.tone}>{status.label}</Pill>
      </div>

      {round.submitted_at && round.ratings ? (
        <div className="mt-3 text-sm">
          <p className="text-muted">Thank you! You answered on {formatDate(round.submitted_at)}.</p>
          <ul className="mt-3 grid gap-1">
            {questions.map((question) => (
              <li key={question.id} className="flex justify-between gap-4">
                <span>{question.text}</span>
                <span className="shrink-0 font-semibold">
                  {round.ratings![question.id]} · {RATING_LABELS[round.ratings![question.id] - 1]}
                </span>
              </li>
            ))}
          </ul>
          {round.comment && <p className="mt-3 italic text-muted">“{round.comment}”</p>}
        </div>
      ) : !round.is_open ? (
        <p className="mt-3 text-sm text-muted">The Housing Office opens this survey when it is time to answer.</p>
      ) : !open ? (
        <div className="mt-4">
          <Button onClick={() => setOpen(true)}>Answer the survey</Button>
          <span className="ml-3 text-sm text-muted">5 short questions, about a minute.</span>
        </div>
      ) : (
        <div className="mt-2">
          <div className="divide-y divide-border">
            {questions.map((question) => (
              <RatingInput
                key={question.id}
                name={`${round.key}-${question.id}`}
                question={question.text}
                value={ratings[question.id]}
                onChange={(value) => setRatings((current) => ({ ...current, [question.id as FeedbackRatingId]: value }))}
                disabled={saving}
              />
            ))}
          </div>
          <label className="mt-3 block text-sm font-semibold" htmlFor={`${round.key}-comment`}>
            Anything else? <span className="font-normal text-muted">(optional)</span>
          </label>
          <textarea
            id={`${round.key}-comment`}
            className={`${textareaClass} mt-2`}
            maxLength={1000}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
            disabled={saving}
          />
          {error && (
            <div className="mt-3">
              <FormMessage tone="danger">{error}</FormMessage>
            </div>
          )}
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button onClick={submit} disabled={!complete} loading={saving}>
              Send feedback
            </Button>
            <Button variant="outline" onClick={() => setOpen(false)} disabled={saving}>
              Cancel
            </Button>
            {!complete && <span className="text-sm text-muted">Answer all 5 questions to send.</span>}
          </div>
        </div>
      )}
    </div>
  );
}

// --- Relocation ----------------------------------------------------------------------------------

function RelocationSection({
  data,
  onSaved,
}: {
  data: StudentRelocations;
  onSaved: (value: StudentRelocations) => void;
}) {
  const [reason, setReason] = useState<RelocationReason | "">("");
  const [details, setDetails] = useState("");
  const [preferred, setPreferred] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState<number | null>(null);

  const tooShort = details.trim().length < 10;

  const submit = async () => {
    if (!reason) return;
    setError(null);
    setSaving(true);
    try {
      onSaved(await api.student.requestRelocation({ reason, details: details.trim(), preferred: preferred.trim() || null }));
      setReason("");
      setDetails("");
      setPreferred("");
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setSaving(false);
    }
  };

  const cancel = async (id: number) => {
    setError(null);
    setCancelling(id);
    try {
      onSaved(await api.student.cancelRelocation(id));
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setCancelling(null);
    }
  };

  return (
    <Card
      title="Relocation request"
      description="Ask the Housing Office to move you to another room. The Housing Office decides and contacts you."
    >
      {data.can_request && (
        <div className="grid gap-4">
          <Select
            label="Reason"
            value={reason}
            onChange={(event) => setReason(event.target.value as RelocationReason | "")}
            disabled={saving}
          >
            <option value="">Choose a reason…</option>
            {RELOCATION_REASONS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </Select>
          <div>
            <label className="text-sm font-medium text-muted" htmlFor="relocation-details">
              What happened? (at least 10 characters)
            </label>
            <textarea
              id="relocation-details"
              className={`${textareaClass} mt-1.5`}
              maxLength={1000}
              value={details}
              onChange={(event) => setDetails(event.target.value)}
              disabled={saving}
            />
          </div>
          <Input
            label="Preferred room or change (optional)"
            placeholder="For example: a quieter room, Block B"
            maxLength={200}
            value={preferred}
            onChange={(event) => setPreferred(event.target.value)}
            disabled={saving}
          />
          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={submit} disabled={!reason || tooShort} loading={saving}>
              Send request
            </Button>
            <span className="text-sm text-muted">Your roommates do not see this request.</span>
          </div>
        </div>
      )}

      {error && (
        <div className="mt-4">
          <FormMessage tone="danger">{error}</FormMessage>
        </div>
      )}

      {data.requests.length > 0 && (
        <div className={data.can_request ? "mt-8" : undefined}>
          <h3 className="mb-3 font-display font-semibold">Your requests</h3>
          <ul className="grid gap-3">
            {data.requests.map((request) => (
              <li key={request.id} className="rounded-card bg-surface-sunken p-4 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <span className="font-semibold">{request.reason_label}</span>
                  <Pill tone={RELOCATION_STATUS[request.status].tone}>{RELOCATION_STATUS[request.status].label}</Pill>
                </div>
                <p className="mt-2">{request.details}</p>
                {request.preferred && <p className="mt-1 text-muted">Preferred: {request.preferred}</p>}
                <p className="mt-2 text-xs text-muted">
                  Sent {formatDate(request.created_at)} from {roomLabel(request.room)}
                  {request.decided_at && request.status !== "pending" && ` · updated ${formatDate(request.decided_at)}`}
                </p>
                {request.manager_comment && (
                  <Callout className="mt-3" title="Housing Office">
                    {request.manager_comment}
                  </Callout>
                )}
                {request.status === "approved" && !request.manager_comment && (
                  <p className="mt-2 text-success">Approved. The Housing Office will contact you about your new room.</p>
                )}
                {request.status === "pending" && (
                  <div className="mt-3">
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => cancel(request.id)}
                      loading={cancelling === request.id}
                    >
                      Cancel request
                    </Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}
