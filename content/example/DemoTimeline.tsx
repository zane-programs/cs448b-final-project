"use client";

// Demo 3: an ordinary React component, imported into the article.
//
// React owns the markup and its own state (`playing`). D3 supplies the scales, the line path
// and the axes. The selected year is not this component's: it is the `year` state declared in
// the article, so the slider in the prose and the cell under this figure stay in step with it.

import * as d3 from "d3";
import { type PointerEvent, useEffect, useRef, useState } from "react";
import { useStore } from "zustand";
import type { State } from "@/notebook/state";
import { totalIn, years } from "./data";

const height = 220;
const margin = { top: 12, right: 16, bottom: 24, left: 36 };
const totals = d3
  .range(years.first, years.last + 1)
  .map((year) => ({ year, total: totalIn(year) }));

export default function DemoTimeline({ year }: { year: State<number> }) {
  const selected = useStore(year);
  const [playing, setPlaying] = useState(false);
  const [width, setWidth] = useState(640);
  const frame = useRef<HTMLDivElement>(null);
  const xAxis = useRef<SVGGElement>(null);
  const yAxis = useRef<SVGGElement>(null);

  // Follow the width of the column the component sits in.
  useEffect(() => {
    if (!frame.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)));
    observer.observe(frame.current);
    return () => observer.disconnect();
  }, []);

  const x = d3.scaleLinear([years.first, years.last], [margin.left, width - margin.right]);
  const y = d3
    .scaleLinear([0, d3.max(totals, (d) => d.total) ?? 0], [height - margin.bottom, margin.top])
    .nice();
  const line = d3
    .line<(typeof totals)[number]>()
    .x((d) => x(d.year))
    .y((d) => y(d.total));

  // The axes are drawn by D3 into elements that React created and otherwise leaves alone.
  useEffect(() => {
    if (!xAxis.current || !yAxis.current) return;
    d3.select(xAxis.current).call(d3.axisBottom(x).ticks(width / 90, "d"));
    d3.select(yAxis.current).call(d3.axisLeft(y).ticks(4));
  });

  // While playing, step one year at a time and wrap around at the end.
  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => {
      year.setState((current) => (current >= years.last ? years.first : current + 1));
    }, 600);
    return () => clearInterval(timer);
  }, [playing, year]);

  function pickYear(event: PointerEvent<SVGSVGElement>) {
    // Only while a button is held or a finger is down, not on a bare hover.
    if (event.type === "pointermove" && event.buttons === 0) return;
    const left = event.currentTarget.getBoundingClientRect().left;
    const nearest = Math.round(x.invert(event.clientX - left));
    year.setState(Math.max(years.first, Math.min(years.last, nearest)));
  }

  return (
    <div ref={frame} className="demo-timeline">
      <div className="demo-toolbar">
        <button type="button" className="control-button" onClick={() => setPlaying(!playing)}>
          {playing ? "Pause" : "Play"}
        </button>
      </div>
      {/* The pointer only offers a second way to set the year. The slider in the prose is
          the keyboard control. */}
      <svg
        viewBox={`0 0 ${width} ${height}`}
        width={width}
        height={height}
        role="img"
        aria-label={`Demo line chart of the placeholder total by year, ${years.first} to ${years.last}. The selected year, ${selected}, is marked.`}
        onPointerDown={pickYear}
        onPointerMove={pickYear}
      >
        <g ref={xAxis} transform={`translate(0,${height - margin.bottom})`} />
        <g ref={yAxis} transform={`translate(${margin.left},0)`} />
        <path d={line(totals) ?? ""} fill="none" stroke="var(--color-mark)" strokeWidth={1.5} />
        <line
          x1={x(selected)}
          x2={x(selected)}
          y1={margin.top}
          y2={height - margin.bottom}
          stroke="var(--color-accent)"
        />
        <circle cx={x(selected)} cy={y(totalIn(selected))} r={4.5} fill="var(--color-accent)" />
      </svg>
    </div>
  );
}
