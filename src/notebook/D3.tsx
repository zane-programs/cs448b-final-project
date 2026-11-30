"use client";

import * as d3 from "d3";
import { type ReactNode, useEffect, useLayoutEffect, useReducer, useRef, useState } from "react";
import type { State } from "./state";

/** What a cell's callback receives as its second argument. */
export interface CellContext {
  /** Width of the cell in CSS pixels. The cell runs again when this changes. */
  width: number;
  /** The `height` prop, or 320 when none was given. */
  height: number;
  /** Aborted when the cell runs again or leaves the page. Pass it to `fetch`. */
  signal: AbortSignal;
  /**
   * Resolves when the cell runs again or leaves the page, like Observable's `invalidation`.
   * Use it to stop timers, simulations and subscriptions: `invalidation.then(() => timer.stop())`.
   */
  invalidation: Promise<void>;
  /** True when the reader asked their system for less motion. Skip or shorten transitions. */
  reducedMotion: boolean;
}

/** A cell returns the DOM node to show: an `<svg>`, a `<div>`, a `<canvas>`, anything. */
type CellOutput = Node | null | undefined;

// A watched state can hold any type of value; the cell only listens for changes.
// biome-ignore lint/suspicious/noExplicitAny: see the line above.
type AnyState = State<any>;

export interface D3Props {
  /** The cell: `(d3, context) => node`. It may be `async`. It runs in the browser only. */
  children: (api: typeof d3, context: CellContext) => CellOutput | PromiseLike<CellOutput>;
  /** A text description of what the cell shows, for readers who cannot see it. */
  alt: string;
  /** Shown under the cell. */
  caption?: ReactNode;
  /**
   * Controls that belong to this figure, such as filters. They are shown directly under the
   * drawing and above the caption. They are React elements, so a re-run of the cell leaves
   * them (and the reader's focus) alone.
   */
  controls?: ReactNode;
  /** Reserves this much vertical space before the cell has drawn, so the page does not jump. */
  height?: number;
  /** How wide the cell is in the article: the text column (default) or one of the breakouts. */
  width?: "text" | "wide" | "page" | "full";
  /** Run the cell again whenever one of these states changes. */
  watch?: AnyState | AnyState[];
  /**
   * Set this when the cell has parts a reader can focus or operate with the keyboard. The cell
   * is then announced as a labelled group whose contents are reachable, not as a single image.
   */
  interactive?: boolean;
  /** Add a "View source" disclosure under the cell. Filled in at build time. */
  showSource?: boolean;
}

/**
 * An inline D3 cell, written in MDX like an Observable cell:
 *
 *     <D3 alt="Demo bars" height={240}>
 *     {(d3, { width, height }) => {
 *       const svg = d3.create("svg").attr("viewBox", [0, 0, width, height])
 *       // ...
 *       return svg.node()
 *     }}
 *     </D3>
 */
export default function D3({
  children,
  alt,
  caption,
  controls,
  height,
  width = "text",
  watch,
  interactive = false,
}: D3Props) {
  const output = useRef<HTMLDivElement>(null);
  const [measuredWidth, setMeasuredWidth] = useState(0);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState("");
  // Counting up is only a way to say "run the cell again".
  const [runs, runAgain] = useReducer((count: number) => count + 1, 0);

  // Measure before the first paint, then follow the width as the window changes.
  useLayoutEffect(() => {
    const element = output.current;
    if (!element) return;
    setMeasuredWidth(Math.round(element.getBoundingClientRect().width));
    const observer = new ResizeObserver(([entry]) => {
      setMeasuredWidth(Math.round(entry.contentRect.width));
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const states = watch === undefined ? [] : Array.isArray(watch) ? watch : [watch];
    const stops = states.map((state) => state.subscribe(runAgain));
    return () => {
      for (const stop of stops) stop();
    };
  }, [watch]);

  // `runs` is a dependency on purpose: a change in a watched state runs the cell again.
  useEffect(() => {
    if (measuredWidth === 0) return;
    const controller = new AbortController();
    const { signal } = controller;
    const invalidation = new Promise<void>((resolve) => {
      signal.addEventListener("abort", () => resolve(), { once: true });
    });
    const context: CellContext = {
      width: measuredWidth,
      height: height ?? 320,
      signal,
      invalidation,
      reducedMotion: window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    };

    // The previous output stays on screen until the new one is ready, so a re-run never
    // flashes an empty cell.
    Promise.resolve()
      .then(() => {
        signal.throwIfAborted();
        return children(d3, context);
      })
      .then(
        (node) => {
          if (signal.aborted) return;
          output.current?.replaceChildren(...(node ? [node] : []));
          setStatus("ready");
        },
        (cause: unknown) => {
          if (signal.aborted) return;
          console.error("A D3 cell failed:", cause);
          output.current?.replaceChildren();
          setError(cause instanceof Error ? cause.message : String(cause));
          setStatus("error");
        },
      );

    return () => controller.abort();
  }, [children, measuredWidth, height, runs]);

  return (
    <figure className="cell" data-width={width} data-status={status}>
      <div className="cell-stage" style={height ? { minHeight: height } : undefined}>
        {/* role="img" hides the drawing's inner nodes from assistive technology and reads `alt`
            in their place. An interactive cell must stay reachable, so it is a group. */}
        {/* biome-ignore lint/a11y/useAriaPropsSupportedByRole: both roles used here take a label. */}
        <div
          ref={output}
          className="cell-output"
          role={interactive ? "group" : "img"}
          aria-label={alt}
        />
        {status === "loading" && (
          <p className="cell-message" role="status">
            Loading…
          </p>
        )}
        {status === "error" && (
          <p className="cell-message" role="alert">
            This figure could not be drawn: {error}
          </p>
        )}
      </div>
      {controls && <div className="cell-controls">{controls}</div>}
      {caption && <figcaption>{caption}</figcaption>}
    </figure>
  );
}
