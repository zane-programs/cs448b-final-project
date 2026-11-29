"use client";

// Controls that bind to a shared state (see state.ts). They are plain native inputs, so
// keyboard and screen-reader behaviour comes from the browser. Every control takes a visible
// `label`. They render as inline elements and can sit inside a sentence or on their own line.

import { type ReactNode, useId } from "react";
import { useStore } from "zustand";
import type { State } from "./state";

/** The current value of a state, as live text inside prose. */
export function Value<T>({
  of,
  format = String,
}: {
  of: State<T>;
  /** Turn the value into what is shown, e.g. `d3.format(",")`. */
  format?: (value: T) => ReactNode;
}) {
  const value = useStore(of);
  return <span className="value">{format(value)}</span>;
}

export function Slider({
  of,
  label,
  min,
  max,
  step = 1,
  format = String,
}: {
  of: State<number>;
  label: string;
  min: number;
  max: number;
  step?: number;
  /** How the value reads, next to the slider and to a screen reader. */
  format?: (value: number) => string;
}) {
  const value = useStore(of);
  const id = useId();
  return (
    <span className="control">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        aria-valuetext={format(value)}
        onChange={(event) => of.setState(Number(event.target.value))}
      />
      {/* The slider already announces its value, so the printed copy is for sighted readers. */}
      <span className="control-value" aria-hidden="true">
        {format(value)}
      </span>
    </span>
  );
}

export function Select<T extends string>({
  of,
  label,
  options,
}: {
  of: State<T>;
  label: string;
  /** The choices: plain values, or values with a different text to show. */
  options: readonly (T | { value: T; label: string })[];
}) {
  const value = useStore(of);
  const id = useId();
  return (
    <span className="control">
      <label htmlFor={id}>{label}</label>
      <select id={id} value={value} onChange={(event) => of.setState(event.target.value as T)}>
        {options.map((option) => {
          const item = typeof option === "string" ? { value: option, label: option } : option;
          return (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          );
        })}
      </select>
    </span>
  );
}

/** An on/off switch for a boolean state. */
export function Toggle({ of, label }: { of: State<boolean>; label: string }) {
  const checked = useStore(of);
  return (
    <label className="control">
      <input
        type="checkbox"
        role="switch"
        aria-checked={checked}
        checked={checked}
        onChange={(event) => of.setState(event.target.checked)}
      />
      {label}
    </label>
  );
}

/** A button that puts a state back to the value it was declared with. */
export function Reset<T>({ of, label }: { of: State<T>; label: string }) {
  const value = useStore(of);
  const initial = of.getInitialState();
  return (
    <button
      type="button"
      className="control-button"
      disabled={Object.is(value, initial)}
      onClick={() => of.setState(initial)}
    >
      {label}
    </button>
  );
}
