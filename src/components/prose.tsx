// Small pieces of article furniture. All styling is in src/styles/prose.css.

import type { ComponentProps, ReactNode } from "react";

/**
 * A margin note. On a wide screen it sits in the right margin beside the paragraph that
 * follows it; on a narrow one it is set in the text column.
 */
export function Aside({ children }: { children: ReactNode }) {
  return (
    <aside className="margin-note">
      <div className="margin-note-body">{children}</div>
    </aside>
  );
}

/** A boxed note for methods, caveats and definitions. */
export function Note({ label = "Note", children }: { label?: string; children: ReactNode }) {
  return (
    <aside className="note" aria-label={label}>
      <p className="note-label" aria-hidden="true">
        {label}
      </p>
      {children}
    </aside>
  );
}

/**
 * A quotation set large.
 *
 * If it repeats a sentence that is already in the text, add `decorative` so screen readers do
 * not read the sentence twice.
 */
export function PullQuote({
  cite,
  decorative = false,
  children,
}: {
  /** Who said it. */
  cite?: ReactNode;
  decorative?: boolean;
  children: ReactNode;
}) {
  return (
    <figure className="pull-quote" data-width="wide" aria-hidden={decorative || undefined}>
      <blockquote>{children}</blockquote>
      {cite && <figcaption>{cite}</figcaption>}
    </figure>
  );
}

/**
 * The checkbox of a Markdown task list (`- [x] done`). Markdown gives it no label, so a screen
 * reader would announce an unnamed checkbox; this names it by its state.
 */
export function TaskCheckbox(props: ComponentProps<"input">) {
  if (props.type !== "checkbox") return <input {...props} />;
  return <input {...props} aria-label={props.checked ? "Done" : "Not done"} />;
}
