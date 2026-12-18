import type { CompatibilityLevel, GroupCategory } from "../../types/api";
import { LEVEL_TONE } from "../matching/levels";
import { Pill, ProgressBar } from "../ui";

/** Overall score and the five category levels of a group (all from the backend). */
export default function GroupCategories({
  overall,
  level,
  categories,
  compact = false,
}: {
  overall: number;
  level: CompatibilityLevel;
  categories: GroupCategory[];
  compact?: boolean;
}) {
  if (compact) {
    return (
      <ul className="flex flex-wrap gap-1.5" aria-label="Compatibility by category">
        <li>
          <Pill tone={LEVEL_TONE[level]}>
            Overall {overall}% · {level}
          </Pill>
        </li>
        {categories.map((item) => (
          <li key={item.category}>
            <Pill tone={LEVEL_TONE[item.level]}>
              {item.title} {item.score}%
            </Pill>
          </li>
        ))}
      </ul>
    );
  }
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-3">
        <p className="font-display font-semibold">Overall compatibility</p>
        <Pill tone={LEVEL_TONE[level]}>
          {overall}% · {level}
        </Pill>
      </div>
      <ul className="flex flex-col gap-3">
        {categories.map((item) => (
          <li key={item.category} className="flex items-center gap-3">
            <ProgressBar
              className="min-w-0 flex-1"
              label={`${item.title} · ${item.weight}%`}
              valueLabel={`${item.score}% · weakest pair ${item.weakest_pair}%`}
              value={item.score}
              tone={LEVEL_TONE[item.level]}
            />
            <Pill tone={LEVEL_TONE[item.level]} className="w-16 justify-center">
              {item.level}
            </Pill>
          </li>
        ))}
      </ul>
      <p className="text-xs text-muted">
        High 80–100, Medium 60–79, Low 0–59. For 3–4 students each category uses the same rule as the room score:
        0.6 × average of the pairs + 0.4 × the weakest pair.
      </p>
    </div>
  );
}
