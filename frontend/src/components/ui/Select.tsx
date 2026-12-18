import { useId, type SelectHTMLAttributes } from "react";

import { cx } from "../../utils/cx";

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
}

/** Native select with the same look as Input. */
export default function Select({ label, id, className, children, ...rest }: SelectProps) {
  const autoId = useId();
  const selectId = id ?? autoId;
  return (
    <div className={cx("flex flex-col gap-1.5", className)}>
      {label && (
        <label htmlFor={selectId} className="text-sm font-medium text-muted">
          {label}
        </label>
      )}
      <select
        id={selectId}
        className="h-11 w-full rounded-control border border-border bg-surface-sunken px-3 text-sm text-text hover:border-border-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
        {...rest}
      >
        {children}
      </select>
    </div>
  );
}
