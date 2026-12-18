import type { SigningStatus } from "../../types/api";
import { formatDate } from "../../utils/studentProgress";
import { Icon, Pill, ProgressBar } from "../ui";

/** Each roommate's signature on the current version, shown separately. */
export default function SigningProgress({ signing }: { signing: SigningStatus }) {
  return (
    <div className="flex flex-col gap-4">
      <ProgressBar
        value={signing.signed}
        max={signing.required}
        label={`Signatures on version ${signing.version}`}
        valueLabel={`${signing.signed} of ${signing.required}`}
        tone={signing.all_signed ? "success" : "accent"}
      />
      <ul className="flex flex-col gap-2">
        {signing.participants.map((person) => (
          <li key={person.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-control bg-surface-sunken px-4 py-3">
            <span
              className={
                person.signed
                  ? "grid size-8 place-items-center rounded-full bg-success/15 text-success"
                  : "grid size-8 place-items-center rounded-full bg-surface-raised text-muted"
              }
            >
              <Icon name={person.signed ? "check" : "clock"} size={16} />
            </span>
            <span className="min-w-0 flex-1 font-semibold">
              {person.full_name}
              {person.is_you && <span className="font-normal text-muted"> (you)</span>}
            </span>
            {person.signed ? (
              <Pill tone="success">Signed {formatDate(person.signed_at)}</Pill>
            ) : (
              <Pill tone="warning">Waiting for signature</Pill>
            )}
            {!person.signed && person.signed_older_version !== null && (
              <p className="w-full text-xs text-muted">
                Signed version {person.signed_older_version}, which was changed afterwards. That signature no longer
                counts.
              </p>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
