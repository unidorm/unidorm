import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { AGREEMENT_STATUS, agreementPath } from "../../components/agreement/labels";
import PageHeader from "../../components/layout/PageHeader";
import { Card, ErrorState, LoadingState, Pill, ProgressBar, Select } from "../../components/ui";
import { ROUTES } from "../../config/routes";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { AgreementStatus } from "../../types/api";
import { formatDate } from "../../utils/studentProgress";

const FILTERS: Array<{ value: AgreementStatus | ""; label: string }> = [
  { value: "", label: "All active" },
  { value: "draft", label: "Draft" },
  { value: "pending_signatures", label: "Pending signatures" },
  { value: "partially_signed", label: "Partially signed" },
  { value: "fully_signed", label: "Fully signed" },
  { value: "cancelled", label: "Cancelled" },
];

export default function AgreementsPage() {
  const [status, setStatus] = useState<AgreementStatus | "">("");
  const load = useCallback((signal: AbortSignal) => api.manager.agreements(status || undefined, signal), [status]);
  const { data, error, loading, reload } = useApi(load);
  // useApi loads once on mount; load again when the filter changes.
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    reload();
  }, [status, reload]);

  return (
    <>
      <PageHeader
        eyebrow="Housing office · Phase 5"
        title="Roommate agreements"
        description="Each approved roommate group gets an agreement made from the students' answers. The students edit and sign it; here you follow the signing progress."
      />
      <Card
        actions={
          <Select
            label="Status"
            value={status}
            className="w-56"
            onChange={(event) => {
              setStatus(event.target.value as AgreementStatus | "");
            }}
          >
            {FILTERS.map((filter) => (
              <option key={filter.value} value={filter.value}>
                {filter.label}
              </option>
            ))}
          </Select>
        }
        title="Agreements"
      >
        {loading && !data ? (
          <LoadingState label="Loading agreements…" />
        ) : error || !data ? (
          <ErrorState error={error} onRetry={reload} title="Could not load the agreements" />
        ) : data.length === 0 ? (
          <p className="text-sm text-muted">
            No agreements here yet. An agreement is created when you approve a roommate group on the{" "}
            <Link to={ROUTES.manager.rooms} className="font-semibold text-accent hover:underline">
              Room groups
            </Link>{" "}
            page.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[48rem] text-left text-sm">
              <thead>
                <tr className="border-b border-border text-xs text-muted">
                  <th className="py-2 font-semibold">Students</th>
                  <th className="py-2 font-semibold">Room</th>
                  <th className="py-2 font-semibold">Version</th>
                  <th className="py-2 font-semibold">Signatures</th>
                  <th className="py-2 pl-4 font-semibold">Status</th>
                  <th className="py-2 font-semibold">Updated</th>
                  <th className="py-2">
                    <span className="sr-only">Open</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {data.map((item) => (
                  <tr key={item.id}>
                    <td className="py-2.5 font-semibold">
                      {item.members.join(", ")}
                      <span className="block text-xs font-normal text-muted">Group #{item.group_id}</span>
                    </td>
                    <td className="py-2.5">{item.room ? `${item.room.number} · ${item.room.building}` : "No room yet"}</td>
                    <td className="py-2.5 tabular-nums">v{item.version}</td>
                    <td className="w-40 py-2.5">
                      <ProgressBar
                        value={item.signed}
                        max={item.required}
                        valueLabel={`${item.signed}/${item.required}`}
                        tone={item.status === "fully_signed" ? "success" : "accent"}
                      />
                    </td>
                    <td className="py-2.5 pl-4">
                      <Pill tone={AGREEMENT_STATUS[item.status].tone}>{AGREEMENT_STATUS[item.status].label}</Pill>
                    </td>
                    <td className="py-2.5">{formatDate(item.cancelled_at ?? item.fully_signed_at ?? item.updated_at)}</td>
                    <td className="py-2.5 text-right">
                      <Link to={agreementPath(item.id)} className="font-semibold text-accent hover:underline">
                        Open
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
