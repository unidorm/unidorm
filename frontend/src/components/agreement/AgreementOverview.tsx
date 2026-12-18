import type { Agreement } from "../../types/api";
import { ROOM_TYPE_LABELS, formatDate } from "../../utils/studentProgress";
import { LEVEL_TONE } from "../matching/levels";
import { Card, Pill } from "../ui";
import { AGREEMENT_STATUS } from "./labels";
import SigningProgress from "./SigningProgress";

function Detail({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-0.5 text-sm font-semibold">{children}</dd>
    </div>
  );
}

/** Title, room, students, group, dates, status and signing progress. Nothing here is editable. */
export default function AgreementOverview({ agreement }: { agreement: Agreement }) {
  const status = AGREEMENT_STATUS[agreement.status];
  const room = agreement.room;
  return (
    <div className="mb-6 grid gap-6 lg:grid-cols-[3fr_2fr]">
      <Card
        eyebrow={`Version ${agreement.version}`}
        title={agreement.title}
        description={status.text}
        actions={<Pill tone={status.tone}>{status.label}</Pill>}
      >
        <dl className="grid gap-4 sm:grid-cols-2">
          <Detail label="Room">
            {room ? `Room ${room.number} · ${room.building}${room.floor !== null ? `, floor ${room.floor}` : ""}` : "Not assigned yet"}
          </Detail>
          <Detail label="Roommate group">
            #{agreement.group_id} · {ROOM_TYPE_LABELS[agreement.room_type]}
            {agreement.compatibility_level && agreement.compatibility_score !== null && (
              <Pill tone={LEVEL_TONE[agreement.compatibility_level]} className="ml-2">
                {agreement.compatibility_score}% · {agreement.compatibility_level}
              </Pill>
            )}
          </Detail>
          <Detail label="Students">{agreement.signing.participants.map((p) => p.full_name).join(", ")}</Detail>
          <Detail label="Group approved">{formatDate(agreement.group_approved_at) || "—"}</Detail>
          <Detail label="Agreement created">{formatDate(agreement.created_at)}</Detail>
          <Detail label="Last change">
            {formatDate(agreement.updated_at)}
            {agreement.updated_by ? ` by ${agreement.updated_by}` : ""}
          </Detail>
          {agreement.fully_signed_at && <Detail label="Fully signed">{formatDate(agreement.fully_signed_at)}</Detail>}
          {agreement.cancelled_at && <Detail label="Cancelled">{formatDate(agreement.cancelled_at)}</Detail>}
        </dl>
      </Card>
      <Card title="Signing progress">
        <SigningProgress signing={agreement.signing} />
      </Card>
    </div>
  );
}
