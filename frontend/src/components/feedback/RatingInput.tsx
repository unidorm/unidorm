import { cx } from "../../utils/cx";
import { RATING_LABELS } from "./labels";

export interface RatingInputProps {
  name: string;
  question: string;
  value: number | undefined;
  onChange: (value: number) => void;
  disabled?: boolean;
}

/** One 1–5 question as five radio buttons (keyboard friendly, works without a mouse). */
export default function RatingInput({ name, question, value, onChange, disabled }: RatingInputProps) {
  return (
    <fieldset disabled={disabled} className="py-3">
      <legend className="text-sm font-semibold">{question}</legend>
      <div className="mt-2 flex flex-wrap gap-2">
        {RATING_LABELS.map((label, index) => {
          const rating = index + 1;
          const checked = value === rating;
          return (
            <label
              key={rating}
              className={cx(
                "flex cursor-pointer items-center gap-2 rounded-control px-3 py-2 text-sm transition-colors",
                "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent",
                checked ? "bg-accent text-on-accent" : "bg-surface-sunken hover:bg-surface-raised",
                disabled && "cursor-not-allowed opacity-60",
              )}
            >
              <input
                type="radio"
                name={name}
                value={rating}
                checked={checked}
                onChange={() => onChange(rating)}
                className="sr-only"
              />
              <span className="font-display font-semibold tabular-nums">{rating}</span>
              <span className={checked ? "" : "text-muted"}>{label}</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
