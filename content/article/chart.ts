import * as d3 from "d3";
import type { State } from "@/notebook/state";
import type { Dish, Hall } from "./data";
import type { Period } from "./Filters";

export const BLUE = "#2a6fbb";
export const RED = "#c8372d";
export const count = d3.format(",");
export const day = d3.utcFormat("%-d %b %Y");

type Root = d3.Selection<HTMLDivElement, undefined, null, undefined>;
type Svg = d3.Selection<SVGSVGElement, undefined, null, undefined>;

export interface View {
  rows: Dish[];
  shown: Dish[];
  start: Date;
  end: Date;
  days: number;
}

export function view(all: Dish[], halls: readonly Hall[], period: Period): View | null {
  const ticked = new Set(halls);
  const rows = all.filter((d) => d.service_trusted && ticked.has(d.dining_hall));
  const [first, last] = d3.extent(rows, (d) => d.date);
  if (!first || !last) return null;
  const start = period.from && period.from > first ? period.from : first;
  const end = period.to && period.to < last ? period.to : last;
  const shown = rows.filter((d) => d.date >= start && d.date <= end);
  if (shown.length === 0) return null;
  return { rows, shown, start, end, days: d3.utcDay.count(start, end) };
}

export function bins(days: number) {
  if (days > 540) return { bin: d3.utcMonth, name: "month", label: d3.utcFormat("%b %Y") };
  if (days > 75) return { bin: d3.utcWeek, name: "week", label: d3.utcFormat("week of %-d %b %Y") };
  return { bin: d3.utcDay, name: "day", label: d3.utcFormat("%a %-d %b %Y") };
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
