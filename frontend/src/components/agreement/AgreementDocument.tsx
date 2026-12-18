import { useId } from "react";

import type { AgreementSection, AgreementTerm } from "../../types/api";
import { cx } from "../../utils/cx";
import { formatDate } from "../../utils/studentProgress";
import { LEVEL_TONE } from "../matching/levels";
import { Button, Card, Icon, Pill } from "../ui";
import { TERM_ORIGIN } from "./labels";

const MAX_TEXT = 1000;
const MAX_LABEL = 120;

const fieldClass =
  "w-full rounded-control border border-border bg-surface-sunken px-3.5 py-2.5 text-sm text-text " +
  "focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30";

interface Props {
  sections: AgreementSection[];
  /** The saved content, to mark terms with unsaved changes. */
  saved?: AgreementSection[];
  editing?: boolean;
  onChange?: (sections: AgreementSection[]) => void;
}

function Basis({ term }: { term: AgreementTerm }) {
  if (term.basis.length === 0) return null;
  return (
    <details className="mt-2 text-xs text-muted">
      <summary className="cursor-pointer select-none font-semibold">Based on your questionnaire answers</summary>
      <ul className="mt-1.5 flex flex-col gap-1.5">
        {term.basis.map((item) => (
          <li key={item.code}>
            <span className="font-semibold">
              {item.code} · {item.question}
            </span>
            <br />
            {item.answers.join(" · ")}
          </li>
        ))}
      </ul>
    </details>
  );
}

function TermView({
  term,
  number,
  editing,
  changed,
  onChange,
  onRemove,
}: {
  term: AgreementTerm;
  number: string;
  editing: boolean;
  changed: boolean;
  onChange: (term: AgreementTerm) => void;
  onRemove: () => void;
}) {
  const id = useId();
  const origin = TERM_ORIGIN[term.origin];
  return (
    <li className={cx("rounded-control px-4 py-3", changed ? "bg-warning/10 ring-1 ring-warning/50" : "bg-surface-sunken")}>
      <div className="flex flex-wrap items-start gap-x-3 gap-y-1">
        <span className="font-display text-sm font-semibold text-muted">{number}</span>
        {editing && term.custom ? (
          <input
            aria-label="Rule title"
            className={cx(fieldClass, "h-9 max-w-sm flex-1 py-1 font-semibold")}
            value={term.label}
            maxLength={MAX_LABEL}
            onChange={(event) => onChange({ ...term, label: event.target.value })}
          />
        ) : (
          <label htmlFor={id} className="min-w-0 flex-1 font-semibold">
            {term.label}
          </label>
        )}
        <span className="flex flex-wrap gap-1.5">
          {changed && <Pill tone="warning">Unsaved</Pill>}
          {term.needs_discussion && term.origin !== "compromise" && <Pill tone="warning">Discuss together</Pill>}
          <span title={origin.hint}>
            <Pill tone={origin.tone}>{origin.label}</Pill>
          </span>
        </span>
      </div>
      {editing ? (
        <>
          <textarea
            id={id}
            className={cx(fieldClass, "mt-2 min-h-20 resize-y")}
            value={term.text}
            maxLength={MAX_TEXT}
            onChange={(event) => onChange({ ...term, text: event.target.value })}
            aria-invalid={term.text.trim() === "" || undefined}
          />
          <div className="mt-1 flex items-center justify-between gap-3 text-xs text-muted">
            <span className={term.text.trim() === "" ? "text-danger" : undefined}>
              {term.text.trim() === "" ? "A term cannot be empty." : `${term.text.length}/${MAX_TEXT}`}
            </span>
            {term.custom && (
              <Button variant="outline" size="sm" onClick={onRemove}>
                <Icon name="close" size={14} />
                Remove rule
              </Button>
            )}
          </div>
        </>
      ) : (
        <p id={id} className="mt-1.5 whitespace-pre-line text-sm leading-relaxed">
          {term.text}
        </p>
      )}
      {term.edited_by && !changed && (
        <p className="mt-1.5 text-xs text-muted">
          {term.custom ? "Added" : "Changed"} by {term.edited_by}
          {term.edited_at ? ` on ${formatDate(term.edited_at)}` : ""}
        </p>
      )}
      <Basis term={term} />
    </li>
  );
}

/** The agreement as a document of six numbered sections. In edit mode the terms become text fields. */
export default function AgreementDocument({ sections, saved, editing = false, onChange }: Props) {
  const savedTerms = new Map(saved?.flatMap((section) => section.terms.map((term) => [term.id, term] as const)) ?? []);

  const update = (sectionIndex: number, terms: AgreementTerm[]) =>
    onChange?.(sections.map((section, index) => (index === sectionIndex ? { ...section, terms } : section)));

  return (
    <div className="flex flex-col gap-6">
      {sections.map((section, sectionIndex) => (
        <Card
          key={section.id}
          eyebrow={`Section ${sectionIndex + 1}`}
          title={section.title}
          description={section.note ?? undefined}
          actions={
            section.compatibility_level && section.compatibility_score !== null ? (
              <Pill tone={LEVEL_TONE[section.compatibility_level]}>
                Compatibility {section.compatibility_score}% · {section.compatibility_level}
              </Pill>
            ) : undefined
          }
        >
          <ol className="flex flex-col gap-3">
            {section.terms.map((term, termIndex) => {
              const before = savedTerms.get(term.id);
              const changed = Boolean(saved) && (!before || before.text !== term.text || before.label !== term.label);
              return (
                <TermView
                  key={term.id}
                  term={term}
                  number={`${sectionIndex + 1}.${termIndex + 1}`}
                  editing={editing}
                  changed={changed}
                  onChange={(next) => update(sectionIndex, section.terms.map((t) => (t.id === term.id ? next : t)))}
                  onRemove={() => update(sectionIndex, section.terms.filter((t) => t.id !== term.id))}
                />
              );
            })}
          </ol>
          {editing && (
            <Button
              variant="secondary"
              size="sm"
              className="mt-3"
              disabled={section.terms.filter((t) => t.custom).length >= 10}
              onClick={() =>
                update(sectionIndex, [
                  ...section.terms,
                  {
                    id: `new-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
                    label: "New rule",
                    text: "",
                    origin: "custom",
                    needs_discussion: false,
                    basis: [],
                    custom: true,
                    edited_by: null,
                    edited_at: null,
                  },
                ])
              }
            >
              <Icon name="plus" size={16} />
              Add a rule
            </Button>
          )}
        </Card>
      ))}
    </div>
  );
}
