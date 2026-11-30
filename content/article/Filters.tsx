"use client";

// Filter controls for the article's figures. Like the controls in src/notebook/controls.tsx,
// each one binds to a shared state (`of`), so a cell that lists the state in `watch` redraws
// when the reader changes it. They are built from native buttons, checkboxes and date inputs,
// so they work from the keyboard without extra code.
//
//     <FilterPane actions={<Reset of={period} label="Show the whole time range" />}>
//       <MultiSelect of={halls} label="Dining halls" options={HALLS} />
//       <DateRange of={period} />
//     </FilterPane>

import { type ReactNode, useEffect, useId, useRef, useState } from "react";
import { useStore } from "zustand";
import type { State } from "@/notebook/state";

/**
 * A bar with a "Filters" button that shows and hides the controls inside it.
 * `actions` are controls that stay in the bar, visible whether the pane is open or not.
 */
export function FilterPane({ children, actions }: { children: ReactNode; actions?: ReactNode }) {
  const [open, setOpen] = useState(false);
  const bodyId = useId();
  return (
    <div className="filter-pane">
      <div className="filter-pane-bar">
        <button
          type="button"
          className="filter-pane-toggle"
          aria-expanded={open}
          aria-controls={bodyId}
          onClick={() => setOpen(!open)}
        >
          Filters
        </button>
        {actions}
      </div>
      <div id={bodyId} className="filter-pane-body" hidden={!open}>
        {children}
      </div>
    </div>
  );
}

/**
 * A dropdown of checkboxes: the state holds the ticked options, in the order of `options`.
 * The first checkbox, "All", ticks or clears every option at once.
 */
export function MultiSelect<T extends string>({
  of,
  label,
  options,
}: {
  of: State<T[]>;
  label: string;
  options: readonly T[];
}) {
  const selected = useStore(of);
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLSpanElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const labelId = useId();
  const buttonId = useId();
  const listId = useId();

  const all = selected.length === options.length;
  const none = selected.length === 0;
  // What the closed dropdown says: "All", "None", up to two names, or a count.
  const summary = all
    ? "All"
    : none
      ? "None"
      : selected.length <= 2
        ? selected.join(", ")
        : `${selected.length} of ${options.length}`;

  function toggle(option: T) {
    const ticked = new Set(selected);
    if (!ticked.delete(option)) ticked.add(option);
    of.setState(options.filter((each) => ticked.has(each)));
  }

  // While the list is open, a press anywhere outside the dropdown closes it.
  useEffect(() => {
    if (!open) return;
    function pressed(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("pointerdown", pressed);
    return () => document.removeEventListener("pointerdown", pressed);
  }, [open]);

  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: the wrapper only listens for Escape and for focus leaving the button and checkboxes inside it; it is not itself a control.
    <span
      ref={root}
      className="multi-select"
      // Escape closes the list and puts focus back on the button that opened it.
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !open) return;
        setOpen(false);
        button.current?.focus();
      }}
      // So does moving on with Tab to something outside the dropdown.
      onBlur={(event) => {
        if (event.relatedTarget && !root.current?.contains(event.relatedTarget)) setOpen(false);
      }}
    >
      <span id={labelId} className="control">
        {label}
      </span>
      <button
        ref={button}
        id={buttonId}
        type="button"
        className="control-button multi-select-button"
        aria-expanded={open}
        aria-controls={listId}
        // Read as "Dining halls, All".
        aria-labelledby={`${labelId} ${buttonId}`}
        onClick={() => setOpen(!open)}
      >
        {summary}
      </button>
      {/* biome-ignore lint/a11y/useSemanticElements: a <fieldset> cannot be laid out as a popup in every browser. */}
      <div
        id={listId}
        className="multi-select-list"
        role="group"
        aria-labelledby={labelId}
        hidden={!open}
      >
        <label className="control multi-select-all">
          <input
            type="checkbox"
            checked={all}
            // A dash, not a tick, while only some options are ticked.
            ref={(input) => {
              if (input) input.indeterminate = !all && !none;
            }}
            onChange={() => of.setState(all ? [] : [...options])}
          />
          All
        </label>
        {options.map((option) => (
          <label key={option} className="control">
            <input
              type="checkbox"
              checked={selected.includes(option)}
              onChange={() => toggle(option)}
            />
            {option}
          </label>
        ))}
      </div>
    </span>
  );
}

/** A stretch of time. `null` at either end means "as far as the data goes". */
export interface Period {
  from: Date | null;
  to: Date | null;
}

/**
 * Two date inputs, "From" and "To", for a Period. An empty input is an open end. This is also
 * the keyboard's (and a touch screen's) way to do what dragging across a chart does.
 */
export function DateRange({ of }: { of: State<Period> }) {
  const period = useStore(of);

  function change(end: "from" | "to", date: Date | null) {
    const next = { ...period, [end]: date };
    // With both ends empty, go back to the state's own first value, so that a <Reset> of the
    // same state can tell that there is nothing left to reset.
    of.setState(next.from || next.to ? next : of.getInitialState());
  }

  return (
    <span className="date-range">
      {(["from", "to"] as const).map((end) => (
        <label key={end} className="control">
          {end === "from" ? "From" : "To"}
          <input
            type="date"
            // Dates are kept at midnight UTC, which is what a date input reads and writes.
            value={period[end]?.toISOString().slice(0, 10) ?? ""}
            onChange={(event) => change(end, event.target.valueAsDate)}
          />
        </label>
      ))}
    </span>
  );
}
