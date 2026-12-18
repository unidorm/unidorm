import { useState } from "react";

import PageHeader from "../../components/layout/PageHeader";
import { Button, Card, ErrorState, FormMessage, LoadingState, Pill, ProgressBar } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import { errorMessage } from "../../services/apiClient";
import type { ManagerFeedbackRound } from "../../types/api";
import { formatDate } from "../../utils/studentProgress";

/** Phase 6: open and close the two feedback rounds and read the anonymous results. */
export default function FeedbackPage() {
  const { data, error, loading, reload, setData } = useApi(api.manager.feedback);
  const [busy, setBusy] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const toggle = async (round: ManagerFeedbackRound) => {
    setActionError(null);
    setBusy(round.key);
    try {
      setData(await api.manager.setFeedbackOpen(round.key, !round.is_open));
    } catch (reason) {
      setActionError(errorMessage(reason));
    } finally {
      setBusy(null);
    }
  };

  return (
    <>
      <PageHeader
        eyebrow="Housing Office · Jastar City"
        title="Feedback surveys"
        description="Student feedback on shared rooms, in two rounds. Open a round when it is time; students who live in a room answer it once. Results are anonymous."
      />
      {actionError && (
        <div className="mb-4">
          <FormMessage tone="danger">{actionError}</FormMessage>
        </div>
      )}
      {loading && !data ? (
        <LoadingState label="Loading feedback…" />
      ) : error || !data ? (
        <ErrorState error={error} onRetry={reload} title="Could not load the feedback surveys" />
      ) : (
        <div className="grid gap-6 xl:grid-cols-2">
          {data.map((round) => (
            <Card
              key={round.key}
              eyebrow={round.timing}
              title={round.title}
              actions={
                <div className="flex items-center gap-3">
                  <Pill tone={round.is_open ? "success" : "neutral"}>{round.is_open ? "Open" : "Closed"}</Pill>
                  <Button
                    size="sm"
                    variant={round.is_open ? "secondary" : "primary"}
                    onClick={() => toggle(round)}
                    loading={busy === round.key}
                  >
                    {round.is_open ? "Close" : "Open"}
                  </Button>
                </div>
              }
            >
              <p className="text-sm text-muted">
                {round.is_open && round.opened_at
                  ? `Open since ${formatDate(round.opened_at)}.`
                  : round.closed_at
                    ? `Closed on ${formatDate(round.closed_at)}.`
                    : "Not opened yet."}
              </p>
              <ProgressBar
                className="mt-4"
                label="Answers"
                value={round.responses}
                max={Math.max(round.placed_students, round.responses, 1)}
                valueLabel={`${round.responses} of ${round.placed_students} students in rooms`}
              />

              <h3 className="mt-6 font-display font-semibold">Average scores (1–5)</h3>
              <ul className="mt-3 grid gap-3">
                {round.averages.map((item) => (
                  <li key={item.id}>
                    <ProgressBar
                      label={item.text}
                      value={item.average ?? 0}
                      max={5}
                      valueLabel={item.average === null ? "—" : item.average.toFixed(1)}
                      tone={item.average === null ? "neutral" : item.average >= 4 ? "success" : item.average >= 3 ? "accent" : "warning"}
                    />
                  </li>
                ))}
              </ul>

              <h3 className="mt-6 font-display font-semibold">Comments</h3>
              {round.comments.length === 0 ? (
                <p className="mt-2 text-sm text-muted">No comments yet.</p>
              ) : (
                <ul className="mt-3 grid max-h-80 gap-2 overflow-y-auto">
                  {round.comments.map((comment, index) => (
                    <li key={index} className="rounded-card bg-surface-sunken p-3 text-sm">
                      “{comment.text}”
                      <span className="mt-1 block text-xs text-muted">{formatDate(comment.submitted_at)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
