
import type { D3Props } from "@/notebook/D3"
import { defineState } from "@/notebook/state"
import { BLUE, bins, brushPeriod, chart, count, empty, filters, RED, resetChip, timeAxis, tooltip, view } from "../chart"
import type { Dish } from "../data"
import { dishes, vegetarian } from "../data"

export const shareFilters = filters()
// the model's label is one definition for every source and published tags are not
export const basis = defineState<"model" | "tags">("model")
// the official site becomes the main source on this day and its tags say no as well as yes
const OFFICIAL_FROM = new Date("2026-09-15")

export const share: D3Props["children"] = async (d3, { width, height, signal }) => {
  const { halls, period } = shareFilters
  const v = view(await dishes.load(signal), halls.getState(), period.getState())
  if (!v) return empty("Nothing to show for these filters.", height)

  const isVeg = basis.getState() === "tags" ? vegetarian : (d: Dish) => d.inferred_veg
  const chartHeight = height - 24
  const margin = { top: 30, right: 84, bottom: 24, left: 40 }
  const plotWidth = width - margin.left - margin.right
  const percent = d3.format(".0%")

  // one point per bin and rows with no value are left out of both shares
  const { bin, label, key } = bins(v.days)
  // a plain loop because two d3.rollup calls over every row took most of the redraw
  const tallies = new Map<number, { veg: number; n: number; sources: Map<Dish["source"], number> }>()
  for (const d of v.rows) {
    let tally = tallies.get(key(d.date))
    if (!tally) tallies.set(key(d.date), (tally = { veg: 0, n: 0, sources: new Map() }))
    tally.sources.set(d.source, (tally.sources.get(d.source) ?? 0) + 1)
    const veg = isVeg(d)
    if (veg === undefined) continue
    tally.n++
    if (veg) tally.veg++
  }
  const points = bin.range(bin.offset(bin.floor(v.start), -1), bin.offset(v.end, 2)).map((start) => {
    const at = tallies.get(+start)
    const veg = at && at.n > 0 ? at.veg / at.n : undefined
    return {
      start,
      date: new Date((+start + +bin.offset(start, 1)) / 2),
      veg,
      meat: veg === undefined ? undefined : 1 - veg,
      n: at?.n ?? 0,
    }
  })
  const drawn = points.filter((d) => d.veg !== undefined)

  const arrillagaFrom = v.rows.find((d) => d.dining_hall === "Arrillaga")?.date
  const othersFrom = v.rows.find((d) => d.dining_hall !== "Arrillaga")?.date
  const bandStart = arrillagaFrom && arrillagaFrom > v.start ? arrillagaFrom : v.start
  const bandEnd = othersFrom && othersFrom < v.end ? othersFrom : v.end

  const x = d3.scaleUtc([v.start, v.end], [margin.left, width - margin.right])
  const y = d3.scaleLinear([0, 1], [chartHeight - margin.bottom, margin.top])

  const root = chart("Vegetarian versus meat")
  const plot = root.append("div").attr("class", "chart")
  const svg = plot.append("svg").attr("viewBox", [0, 0, width, chartHeight]).attr("aria-hidden", "true")

  if (arrillagaFrom && bandStart < bandEnd) {
    const bandWidth = x(bandEnd) - x(bandStart)
    svg.append("rect")
      .attr("class", "arrillaga-only")
      .attr("x", x(bandStart))
      .attr("y", margin.top)
      .attr("width", bandWidth)
      .attr("height", y(0) - margin.top)
      .attr("fill", "var(--color-tint)")
    if (bandEnd < v.end) {
      svg.append("line")
        .attr("x1", x(bandEnd))
        .attr("x2", x(bandEnd))
        .attr("y1", margin.top)
        .attr("y2", y(0))
        .attr("stroke", "var(--color-ink-faint)")
        .attr("stroke-dasharray", "3 3")
    }
    if (bandWidth > 80) {
      svg.append("text")
        .attr("y", y(0.5))
        .attr("font-size", 12)
        .attr("fill", "var(--color-ink-soft)")
        .selectAll("tspan")
        .data(["Arrillaga", "only"])
        .join("tspan")
        .attr("x", x(bandStart) + 6)
        .attr("dy", (word, i) => (i === 0 ? 0 : "1.2em"))
        .text((word) => word)
    }
  }

  if (basis.getState() === "tags" && OFFICIAL_FROM > v.start && OFFICIAL_FROM < v.end) {
    svg.append("line")
      .attr("class", "official-from")
      .attr("x1", x(OFFICIAL_FROM))
      .attr("x2", x(OFFICIAL_FROM))
      .attr("y1", margin.top)
      .attr("y2", y(0))
      .attr("stroke", "var(--color-ink-faint)")
      .attr("stroke-dasharray", "3 3")
    svg.append("text")
      .attr("y", y(0.5))
      .attr("font-size", 12)
      .attr("text-anchor", "end")
      .attr("fill", "var(--color-ink-soft)")
      .selectAll("tspan")
      .data(["official", "tags start"])
      .join("tspan")
      .attr("x", x(OFFICIAL_FROM) - 6)
      .attr("dy", (word, i) => (i === 0 ? 0 : "1.2em"))
      .text((word) => word)
  }

  const sourceNames = { "entree-today": "menu archive", stanfood: "Stanfood app", rde: "official site" }
  const runs: { source: Dish["source"]; from: Date; to: Date }[] = []
  for (const start of bin.range(bin.floor(v.start), bin.offset(bin.floor(v.end), 1))) {
    const source = d3.greatest(tallies.get(+start)?.sources ?? [], (d) => d[1])?.[0]
    if (!source) continue
    const open = runs[runs.length - 1]
    if (open && open.source === source) open.to = bin.offset(start, 1)
    else runs.push({ source, from: start, to: bin.offset(start, 1) })
  }
  const strip = svg.append("g").selectAll("g").data(runs).join("g")
  const edge = (date: Date) => Math.max(margin.left, Math.min(width - margin.right, x(date)))
  strip.append("line")
    .attr("x1", (d) => edge(d.from) + 1)
    .attr("x2", (d) => edge(d.to) - 1)
    .attr("y1", margin.top - 8)
    .attr("y2", margin.top - 8)
    .attr("stroke", "var(--color-ink-faint)")
    .attr("stroke-width", 2)
  const roomy = (d: (typeof runs)[number]) => edge(d.to) - edge(d.from) > 84
  strip.filter((d, i) => roomy(d) || i === 0 || i === runs.length - 1)
    .append("text")
    .attr("x", (d, i) => (roomy(d) ? (edge(d.from) + edge(d.to)) / 2 : i === 0 ? edge(d.from) : edge(d.to)))
    .attr("y", margin.top - 14)
    .attr("text-anchor", (d, i) => (roomy(d) ? "middle" : i === 0 ? "start" : "end"))
    .attr("font-size", 10)
    .attr("fill", "var(--color-ink-faint)")
    .text((d) => sourceNames[d.source])

  svg.append("g").attr("transform", `translate(0,${y(0)})`).call(timeAxis(x, v.days, plotWidth))
  svg.append("g")
    .attr("transform", `translate(${margin.left},0)`)
    .call(d3.axisLeft(y).ticks(5, "%").tickSize(-plotWidth))
    .call((axis) => axis.select(".domain").remove())
    .call((axis) => axis.selectAll(".tick line").attr("stroke", "var(--color-rule)"))

  svg.append("clipPath")
    .attr("id", "share-clip")
    .append("rect")
    .attr("x", margin.left)
    .attr("width", plotWidth)
    .attr("height", chartHeight)
  const last = drawn.filter((d) => d.date <= v.end).pop()
  const series = [
    { name: "vegetarian", color: BLUE, key: "veg" },
    { name: "meat", color: RED, key: "meat" },
  ] as const
  // a least squares line through the points in view for each series
  const fitted = drawn.filter((d) => d.date >= v.start && d.date <= v.end)
  const trend = (key: "veg" | "meat") => {
    const meanX = d3.mean(fitted, (d) => +d.date) ?? 0
    const meanY = d3.mean(fitted, (d) => d[key] ?? 0) ?? 0
    const spread = d3.sum(fitted, (d) => (+d.date - meanX) ** 2)
    const slope = spread > 0 ? d3.sum(fitted, (d) => (+d.date - meanX) * ((d[key] ?? 0) - meanY)) / spread : 0
    return { slope, at: (date: Date) => meanY + slope * (+date - meanX) }
  }
  for (const { name, color, key } of series) {
    if (fitted.length > 2) {
      const { at } = trend(key)
      svg.append("line")
        .attr("class", "trend")
        .attr("clip-path", "url(#share-clip)")
        .attr("x1", x(v.start))
        .attr("x2", x(v.end))
        .attr("y1", y(at(v.start)))
        .attr("y2", y(at(v.end)))
        .attr("stroke", color)
        .attr("stroke-width", 1.25)
        .attr("stroke-dasharray", "5 4")
        .attr("opacity", 0.7)
    }
    const line = d3.line<(typeof points)[number]>()
      .defined((d) => d[key] !== undefined)
      .x((d) => x(d.date))
      .y((d) => y(d[key] ?? 0))
    svg.append("path")
      .attr("clip-path", "url(#share-clip)")
      .attr("d", line(points))
      .attr("fill", "none")
      .attr("stroke", color)
      .attr("stroke-width", 2)
      .attr("stroke-linejoin", "round")
    if (last) {
      const other = key === "veg" ? "meat" : "veg"
      const gap = y(last[key] ?? 0) - y(last[other] ?? 0)
      const nudge = Math.abs(gap) < 14 ? ((gap <= 0 ? -1 : 1) * (14 - Math.abs(gap))) / 2 : 0
      svg.append("text")
        .attr("x", width - margin.right + 6)
        .attr("y", y(last[key] ?? 0) + nudge)
        .attr("dy", "0.32em")
        .attr("font-size", 12)
        .attr("fill", "var(--color-ink)")
        .text(name)
    }
  }

  const marker = svg.append("g").attr("display", "none")
  marker.append("line").attr("y1", margin.top).attr("y2", y(0)).attr("stroke", "var(--color-ink-soft)")
  const dots = marker.selectAll("circle").data(series).join("circle").attr("r", 4).attr("fill", (d) => d.color).attr("stroke", "var(--color-paper)").attr("stroke-width", 1.5)
  const tip = tooltip(plot)

  brushPeriod(svg, x, [[margin.left, margin.top], [width - margin.right, y(0)]], period)
    .on("pointermove", (event) => {
      const at = x.invert(d3.pointer(event, svg.node())[0])
      const point = d3.least(drawn, (d) => Math.abs(+d.date - +at))
      if (!point || point.veg === undefined || point.meat === undefined) return
      marker.attr("display", null).attr("transform", `translate(${x(point.date)},0)`)
      dots.attr("cy", (d) => y(point[d.key] ?? 0))
      tip.show(
        [label(point.start), `vegetarian ${percent(point.veg)}`, `meat ${percent(point.meat)}`, `${count(point.n)} dishes`],
        x(point.date),
        y(point.veg),
      )
    })
    .on("pointerleave", () => {
      marker.attr("display", "none")
      tip.hide()
    })
  resetChip(plot, period, margin.top + 6, margin.right + 6)

  if (fitted.length > 2) {
    const perYear = trend("veg").slope * 365.25 * 24 * 3600 * 1000
    root.append("p")
      .attr("class", "chart-note")
      .text(`Dashed lines are straight-line fits. Vegetarian: ${d3.format("+.1f")(perYear * 100)} points a year.`)
  }
  const leftOut = v.shown.filter((d) => isVeg(d) === undefined).length
  if (leftOut > 0) {
    root.append("p")
      .attr("class", "chart-note")
      .text(`${d3.format(".1%")(leftOut / v.shown.length)} of dishes have no value here and are left out.`)
  }
  return root.node()
}
