import * as d3 from "d3";
import { defineState, type State } from "@/notebook/state";
import { type Dish, HALLS, type Hall } from "./data";
import type { Period } from "./Filters";

export const BLUE = "#2a6fbb";
export const RED = "#c8372d";
export const count = d3.format(",");
export const day = d3.utcFormat("%-d %b %Y");

type Root = d3.Selection<HTMLDivElement, undefined, null, undefined>;
type Svg = d3.Selection<SVGSVGElement, undefined, null, undefined>;

// each figure has its own halls and dates and figures that should move together share one of these
export function filters() {
  return {
    halls: defineState<Hall[]>([...HALLS]),
    period: defineState<Period>({ from: null, to: null }),
  };
}

export interface View {
  rows: Dish[];
  shown: Dish[];
  start: Date;
  end: Date;
  days: number;
}

const byTime = d3.bisector((d: Dish) => +d.date);

// the rows are in date order so the ends are the extent and a date range is one slice
export function view(all: Dish[], halls: readonly Hall[], period: Period): View | null {
  const ticked = new Set(halls);
  const rows = all.filter((d) => d.service_trusted && ticked.has(d.dining_hall));
  if (rows.length === 0) return null;
  const first = rows[0].date;
  const last = rows[rows.length - 1].date;
  const start = period.from && period.from > first ? period.from : first;
  const end = period.to && period.to < last ? period.to : last;
  const shown = rows.slice(byTime.left(rows, +start), byTime.right(rows, +end));
  if (shown.length === 0) return null;
  return { rows, shown, start, end, days: d3.utcDay.count(start, end) };
}

export function bins(days: number) {
  if (days > 540) return binned(d3.utcMonth, "month", "%b %Y");
  if (days > 75) return binned(d3.utcWeek, "week", "week of %-d %b %Y");
  return binned(d3.utcDay, "day", "%a %-d %b %Y");
}

// key is the start of a date's bin as a number and each day is floored only once
export function binned(bin: d3.CountableTimeInterval, name: string, format: string) {
  const known = new Map<Date, number>();
  const key = (date: Date) => {
    let start = known.get(date);
    if (start === undefined) {
      start = +bin.floor(date);
      known.set(date, start);
    }
    return start;
  };
  return { bin, name, label: d3.utcFormat(format), key };
}

// rows per key and a plain loop because d3.rollup is slow over a few hundred thousand rows
export function countBy<T>(rows: Iterable<T>, key: (row: T) => number) {
  const counts = new Map<number, number>();
  for (const row of rows) {
    const at = key(row);
    counts.set(at, (counts.get(at) ?? 0) + 1);
  }
  return counts;
}

export function chart(title: string, className = "") {
  const root = d3.create("div").attr("class", `chart ${className}`.trim()) as Root;
  root.append("h2").attr("class", "chart-title").text(title);
  return root;
}

export function empty(text: string, height: number) {
  return d3
    .create("p")
    .attr("class", "chart-empty")
    .style("height", `${height}px`)
    .text(text)
    .node();
}

export function timeAxis(x: d3.ScaleTime<number, number>, days: number, plotWidth: number) {
  const ticks = Math.max(2, Math.floor(plotWidth / 90));
  return d3
    .axisBottom(x)
    .ticks(days < ticks ? d3.utcDay : ticks)
    .tickSizeOuter(0);
}

export function tooltip(root: Root) {
  const tip = root.append("div").attr("class", "chart-tip").attr("hidden", "");
  return {
    show(lines: string[], x: number, y: number) {
      tip.attr("hidden", null).selectAll("div").data(lines).join("div").text(String);
      const box = tip.node() as HTMLDivElement;
      const width = (root.node() as HTMLDivElement).clientWidth;
      const left = x + 14 + box.offsetWidth > width ? x - 14 - box.offsetWidth : x + 14;
      tip.style("left", `${Math.max(0, left)}px`).style("top", `${Math.max(0, y - 10)}px`);
    },
    hide() {
      tip.attr("hidden", "");
    },
  };
}

// mouse and pen only so a touch drag over the chart still scrolls the page
export function brushPeriod(
  svg: Svg,
  x: d3.ScaleTime<number, number>,
  extent: [[number, number], [number, number]],
  period: State<Period>,
) {
  const brush = d3
    .brushX<undefined>()
    .extent(extent)
    .touchable(false)
    .on("end", ({ selection }) => {
      if (!selection) return;
      const [left, right] = selection as [number, number];
      const from = d3.utcDay.round(x.invert(left));
      const to = d3.utcDay.round(x.invert(right));
      if (from < to) period.setState({ from, to });
    });
  return svg.append("g").attr("class", "chart-brush").call(brush);
}

// a mouse shortcut next to the accessible reset button in the filter bar
export function resetChip(root: Root, period: State<Period>, top: number, right: number) {
  const { from, to } = period.getState();
  if (!from && !to) return;
  root
    .append("button")
    .attr("type", "button")
    .attr("class", "chart-reset")
    .attr("tabindex", -1)
    .attr("aria-hidden", "true")
    .style("top", `${top}px`)
    .style("right", `${right}px`)
    .text("Show all dates")
    .on("click", () => period.setState(period.getInitialState()));
}
