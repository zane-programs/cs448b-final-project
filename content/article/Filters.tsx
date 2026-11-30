"use client";

import { type ReactNode, useEffect, useId, useRef, useState } from "react";
import { useStore } from "zustand";
import { Reset } from "@/notebook/controls";
import type { State } from "@/notebook/state";

export interface Period {
  from: Date | null;
  to: Date | null;
}

const day = (date: Date) =>
  date.toLocaleDateString("en-US", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });

export function FilterPane({
  children,
  actions,
  summary,
}: {
  children: ReactNode;
  actions?: ReactNode;
  summary?: string;
}) {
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
          {summary && <span className="filter-pane-summary">{summary}</span>}
        </button>
        {actions}
      </div>
      <div id={bodyId} className="filter-pane-body" hidden={!open}>
        {children}
      </div>
    </div>
  );
}

export function HallTimeFilters<T extends string>({
  halls,
  period,
  options,
}: {
  halls: State<T[]>;
  period: State<Period>;
  options: readonly T[];
}) {
  const ticked = useStore(halls);
  const { from, to } = useStore(period);
  const where =
    ticked.length === options.length
      ? "all halls"
      : ticked.length === 0
        ? "no halls"
        : ticked.length <= 2
          ? ticked.join(", ")
          : `${ticked.length} halls`;
  const when =
    from || to ? `${from ? day(from) : "start"} to ${to ? day(to) : "latest"}` : "all dates";
  return (
    <FilterPane
      summary={`${where}, ${when}`}
      actions={<Reset of={period} label="Show all dates" />}
    >
      <MultiSelect of={halls} label="Dining halls" options={options} />
      <DateRange of={period} />
    </FilterPane>
  );
}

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

  useEffect(() => {
    if (!open) return;
    function pressed(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("pointerdown", pressed);
    return () => document.removeEventListener("pointerdown", pressed);
  }, [open]);

  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: the wrapper only catches escape and focus leaving its own controls
    <span
      ref={root}
      className="multi-select"
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !open) return;
        setOpen(false);
        button.current?.focus();
      }}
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
        aria-labelledby={`${labelId} ${buttonId}`}
        onClick={() => setOpen(!open)}
      >
        {summary}
      </button>
      {/* biome-ignore lint/a11y/useSemanticElements: a fieldset cannot be laid out as a popup in every browser */}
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

export function DateRange({ of }: { of: State<Period> }) {
  const period = useStore(of);

  function change(end: "from" | "to", date: Date | null) {
    const next = { ...period, [end]: date };
    // both ends empty means the initial state so a reset button can tell
    of.setState(next.from || next.to ? next : of.getInitialState());
  }

  return (
    <span className="date-range">
      {(["from", "to"] as const).map((end) => (
        <label key={end} className="control">
          {end === "from" ? "From" : "To"}
          <input
            type="date"
            value={period[end]?.toISOString().slice(0, 10) ?? ""}
            onChange={(event) => change(end, event.target.valueAsDate)}
          />
        </label>
      ))}
    </span>
  );
}

export function Choice<T extends string>({
  of,
  label,
  options,
}: {
  of: State<T>;
  label: string;
  options: readonly { value: T; label: string }[];
}) {
  const value = useStore(of);
  const name = useId();
  const labelId = useId();
  return (
    <span className="choice" role="radiogroup" aria-labelledby={labelId}>
      <span id={labelId} className="control">
        {label}
      </span>
      <span className="choice-options">
        {options.map((option) => (
          <label key={option.value} className="choice-option">
            <input
              type="radio"
              name={name}
              checked={value === option.value}
              onChange={() => of.setState(option.value)}
            />
            <span>{option.label}</span>
          </label>
        ))}
      </span>
    </span>
  );
}

export function ControlRow({ children }: { children: ReactNode }) {
  return <div className="control-row">{children}</div>;
}
