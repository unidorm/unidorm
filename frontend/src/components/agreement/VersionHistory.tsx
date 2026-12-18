import type { Agreement } from "../../types/api";
import { formatDate } from "../../utils/studentProgress";
import { Card, Pill } from "../ui";

/** Every version and every signature ever given (old signatures are kept, but only count for their version). */
export default function VersionHistory({ agreement }: { agreement: Agreement }) {
  return (
    <Card
      title="Version history"
      description="Each saved change creates a new version. A signature only counts for the version it was given on."
    >
      <ol className="flex flex-col gap-3">
        {agreement.versions.map((version) => {
          const signatures = agreement.signatures.filter((s) => s.agreement_version === version.version);
          return (
            <li key={version.version} className="rounded-control bg-surface-sunken px-4 py-3 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold">Version {version.version}</span>
                {version.version === agreement.version && <Pill tone="accent">Current</Pill>}
                <span className="text-muted">{formatDate(version.created_at)}</span>
              </div>
              <p className="mt-1 text-muted">{version.change_summary}</p>
              {signatures.length > 0 && (
                <p className="mt-1 text-xs">
                  Signed by{" "}
                  {signatures.map((s) => `${s.full_name} (${formatDate(s.signed_at)})`).join(", ")}
                  {version.version !== agreement.version && " · no longer valid for the current version"}
                </p>
              )}
              <p className="mt-1 break-all font-mono text-[0.6875rem] text-muted" title="SHA-256 of this version's text">
                {version.content_hash.slice(0, 16)}…
              </p>
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
