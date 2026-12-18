import type { RedFlag, RedFlagCounts } from "../../types/api";
import { Icon, Pill } from "../ui";
import { SEVERITY } from "./labels";

export function RedFlagBadges({ counts }: { counts: RedFlagCounts }) {
  if (counts.high === 0 && counts.medium === 0) return <Pill tone="success">No red flags</Pill>;
  return (
    <span className="inline-flex flex-wrap gap-1.5">
      {counts.high > 0 && (
        <Pill tone="danger">
          <Icon name="flag" size={12} className="mr-1" />
          {counts.high} high
        </Pill>
      )}
      {counts.medium > 0 && <Pill tone="warning">{counts.medium} medium</Pill>}
    </span>
  );
}

/** Potential conflicts, each tied to a scoring rule and the students' real answers. */
export default function RedFlagList({ flags, showPair = true }: { flags: RedFlag[]; showPair?: boolean }) {
  if (flags.length === 0) {
    return (
      <p className="rounded-control bg-success/10 px-4 py-3 text-sm text-success">
        No red flags: every scoring rule is at 60% or more for every pair.
      </p>
    );
  }
  return (
    <ul className="flex flex-col gap-3">
      {flags.map((flag) => (
        <li
          key={`${flag.student_1.id}-${flag.student_2.id}-${flag.rule}`}
          className="rounded-card bg-surface-sunken p-4"
        >
          <div className="flex flex-wrap items-center gap-2">
            <Pill tone={SEVERITY[flag.severity].tone}>{SEVERITY[flag.severity].label}</Pill>
            <Pill>{flag.category_title}</Pill>
            <span className="text-xs text-muted">rule score {flag.rule_score}%</span>
          </div>
          <p className="mt-2 font-semibold">{flag.title}</p>
          {showPair && (
            <p className="text-sm text-muted">
              {flag.student_1.full_name} and {flag.student_2.full_name}
            </p>
          )}
          <div className="mt-2 overflow-x-auto">
            <table className="w-full min-w-[28rem] text-left text-sm">
              <thead>
                <tr className="text-xs text-muted">
                  <th className="py-1 pr-3 font-semibold">Question</th>
                  <th className="py-1 pr-3 font-semibold">{flag.student_1.full_name}</th>
                  <th className="py-1 font-semibold">{flag.student_2.full_name}</th>
                </tr>
              </thead>
              <tbody>
                {flag.evidence.map((item) => (
                  <tr key={item.code} className="align-top">
                    <td className="py-1 pr-3 text-muted">
                      <b className="text-text">{item.code}</b> {item.question}
                    </td>
                    <td className="py-1 pr-3">{item.answer_1 ?? <span className="text-danger">not answered</span>}</td>
                    <td className="py-1">{item.answer_2 ?? <span className="text-danger">not answered</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </li>
      ))}
    </ul>
  );
}
