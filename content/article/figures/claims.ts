import type * as d3 from "d3"
import type { D3Props } from "@/notebook/D3"
import { defineState } from "@/notebook/state"
import { bins, brushPeriod, chart, count, day, empty, filters, resetChip, timeAxis, tooltip, view } from "../chart"
import type { Claim, Dish } from "../data"
import { CLAIMS, claimDays, servingDays } from "../data"

export const claimFilters = filters()
export const evidence = defineState<"all" | "same-day">("all")
export const claim = defineState<Claim["key"]>("veg")

export const claims: D3Props["children"] = async (d3, { width, height, signal, invalidation }) => {
  const { halls, period } = claimFilters
  // one listing per hall and day is enough to find the dates in view
  const [served, perDay] = await Promise.all([servingDays.load(signal), claimDays.load(signal)])
  const v = view(served, halls.getState(), period.getState())
  if (!v) return empty("Nothing to show for these filters.", height)

  const sameDayOnly = evidence.getState() === "same-day"
  const left = width < 520 ? 108 : 156
  const right = 8
  const detailHeight = 210
  const stripHeight = 30
  const rate = d3.format(".2~%")
  // a bin with fewer checked listings than this has no rate
  const minChecked = 40

  const days = v.days
  const { bin, label, key } = bins(days)
  const starts = bin.range(bin.floor(v.start), bin.offset(bin.floor(v.end), 1))
  const x = d3.scaleUtc([v.start, v.end], [left, width - right]).clamp(true)

  // the counts are arrays with one slot per bin and they are summed from the per-day table
  const slots = new Map(starts.map((start, i) => [+start, i]))
  const zeros = () => starts.map(() => 0)
  const counts = CLAIMS.map((claimed) => ({
    key: claimed.key,
    name: claimed.name,
    madeIn: zeros(),
    checkedIn: zeros(),
    ownIn: zeros(),
    otherIn: zeros(),
    checked: 0,
    wrong: [] as Dish[],
    lastMade: undefined as Date | undefined,
  }))
  const ticked = new Set(halls.getState())
  for (const each of perDay) {
    if (!ticked.has(each.hall) || each.date < v.start || each.date > v.end) continue
    const at = slots.get(key(each.date)) as number
    each.claims.forEach((claimed, i) => {
      if (claimed.made === 0) return
      const row = counts[i]
      // only listings judged from a published ingredient list count as checked
      const checked = claimed.checkedOwn + (sameDayOnly ? 0 : claimed.checkedOther)
      row.madeIn[at] += claimed.made
      row.lastMade = each.date
      row.checkedIn[at] += checked
      row.checked += checked
      row.ownIn[at] += claimed.wrongOwn.length
      row.wrong.push(...claimed.wrongOwn)
      if (sameDayOnly) return
      row.otherIn[at] += claimed.wrongOther.length
      row.wrong.push(...claimed.wrongOther)
    })
  }
  const rows = counts.map((row) => ({
    ...row,
    points: starts.map((start, i) => {
      const n = row.checkedIn[i]
      const own = row.ownIn[i]
      const other = row.otherIn[i]
      return {
        start,
        end: bin.offset(start, 1),
        made: row.madeIn[i],
        n,
        wrong: own + other,
        ownRate: n >= minChecked ? own / n : undefined,
        rate: n >= minChecked ? (own + other) / n : undefined,
      }
    }),
  }))
  type Row = (typeof rows)[number]
  type Point = Row["points"][number]

  const gaps = (row: Row) => {
    const runs: [Date, Date][] = []
    for (const point of row.points) {
      if (point.made > 0) continue
      const open = runs[runs.length - 1]
      if (open && +open[1] === +point.start) open[1] = point.end
      else runs.push([point.start, point.end])
    }
    return runs.map(([from, to]) => [Math.max(left, x(from)), Math.min(width - right, x(to))])
  }
  const drawAreas = (svg: d3.Selection<SVGSVGElement, any, any, any>, row: Row, y: d3.ScaleLinear<number, number>) => {
    for (const [from, to] of gaps(row)) {
      svg.append("rect")
        .attr("x", from)
        .attr("y", y.range()[1])
        .attr("width", Math.max(0, to - from))
        .attr("height", y(0) - y.range()[1])
        .attr("fill", "var(--color-rule)")
        .attr("fill-opacity", 0.55)
    }
    const checkedBins = row.points.filter((d) => d.rate !== undefined)
    const bars = (key: "rate" | "ownRate", opacity: number) =>
      svg.append("g")
        .attr("fill", "var(--color-accent)")
        .attr("fill-opacity", opacity)
        .attr("shape-rendering", "crispEdges")
        .selectAll("rect")
        .data(checkedBins)
        .join("rect")
        .attr("x", (d) => x(d.start))
        .attr("width", (d) => Math.max(0, x(d.end) - x(d.start)))
        .attr("y", (d) => y(d[key] ?? 0))
        .attr("height", (d) => y(0) - y(d[key] ?? 0))
    if (!sameDayOnly) bars("rate", 0.35)
    bars("ownRate", 1)
    svg.append("g")
      .attr("stroke", "var(--color-ink-faint)")
      .selectAll("line")
      .data(checkedBins)
      .join("line")
      .attr("x1", (d) => x(d.start))
      .attr("x2", (d) => x(d.end))
      .attr("y1", y(0))
      .attr("y2", y(0))
  }

  const root = chart("When tags and ingredients disagree")
  const heading = root.append("div").attr("class", "claim-heading")
  root.append("div")
    .attr("class", "chart-legend")
    .selectAll("span")
    .data(sameDayOnly ? [["same-day ingredient list", 100]] : [["same-day ingredient list", 100], ["lists from other days", 35]])
    .join("span")
    .style("--swatch", ([, mix]) => `color-mix(in srgb, var(--color-accent) ${mix}%, var(--color-paper))`)
    .text(([name]) => name)
  const plot = root.append("div").attr("class", "chart")
  const detail = plot.append("svg").attr("viewBox", [0, 0, width, detailHeight]).attr("aria-hidden", "true")
  const tip = tooltip(root)

  const shared = d3.scaleLinear([0, d3.max(rows, (row) => d3.max(row.points, (d) => d.rate)) || 0.01], [stripHeight, 3])
  const buttons = root.selectAll("button.claim-row")
    .data(rows)
    .join("button")
    .attr("type", "button")
    .attr("class", "claim-row")
    .on("click", (event, row) => claim.setState(row.key))
  buttons.each(function (row) {
    const strip = d3.select(this).append("svg").attr("viewBox", [0, 0, width, stripHeight + 1]).attr("aria-hidden", "true")
    drawAreas(strip, row, shared)
  })
  const names = buttons.append("span").attr("class", "claim-label").style("width", `${left}px`)
  names.append("span").attr("class", "claim-name").text((row) => row.name)
  names.append("span").attr("class", "claim-total").text((row) => (row.checked ? rate(row.wrong.length / row.checked) : "no tags"))

  const dishList = root.append("div").attr("class", "claim-dishes")

  // the selected claim is redrawn in place so keyboard focus stays on its row
  function show() {
    const selected = rows.find((row) => row.key === claim.getState()) ?? rows[0]
    buttons.attr("aria-pressed", (row) => String(row.key === selected.key))
    heading.text(
      selected.checked
        ? `${selected.name}: ${count(selected.wrong.length)} of ${count(selected.checked)} listings contradicted`
        : `${selected.name}: no tags to check`,
    )

    const top = 10
    const bottom = detailHeight - 22
    const y = d3.scaleLinear([0, d3.max(selected.points, (d) => d.rate) || 0.01], [bottom, top]).nice(4)
    detail.selectAll("*").remove()
    detail.append("g")
      .attr("transform", `translate(${left},0)`)
      .call(d3.axisLeft(y).ticks(4).tickFormat(rate).tickSize(-(width - left - right)))
      .call((axis) => axis.select(".domain").remove())
      .call((axis) => axis.selectAll(".tick line").attr("stroke", "var(--color-rule)"))
    drawAreas(detail, selected, y)
    for (const [from, to] of gaps(selected)) {
      const recent = to - from < 110 && to >= width - right - 1 && selected.lastMade
      if (to - from < 110 && !recent) continue
      detail.append("text")
        .attr("x", recent ? from - 5 : from + 6)
        .attr("y", top + 16)
        .attr("text-anchor", recent ? "end" : "start")
        .attr("font-size", 11)
        .attr("fill", "var(--color-ink-soft)")
        .text(`no ${selected.name.toLowerCase()} tags` + (recent ? ` after ${day(recent)}` : ""))
    }
    detail.append("g").attr("transform", `translate(0,${bottom})`).call(timeAxis(x, days, width - left - right))

    const marker = detail.append("line").attr("y1", top).attr("y2", bottom).attr("stroke", "var(--color-ink-soft)").attr("display", "none")
    brushPeriod(detail, x, [[left, top], [width - right, bottom]], period)
      .on("pointermove", (event) => {
        const at = x.invert(d3.pointer(event, detail.node())[0])
        const point = selected.points.find((d) => d.start <= at && at < d.end)
        if (!point) return
        const middle = (x(point.start) + x(point.end)) / 2
        marker.attr("display", null).attr("x1", middle).attr("x2", middle)
        const lines =
          point.made === 0
            ? [label(point.start), `no ${selected.name.toLowerCase()} tags`]
            : point.rate === undefined
              ? [label(point.start), "too few to check"]
              : [label(point.start), rate(point.rate), `${count(point.wrong)} of ${count(point.n)} listings`]
        tip.show(lines, middle, d3.pointer(event, root.node())[1])
      })
      .on("pointerleave", () => {
        marker.attr("display", "none")
        tip.hide()
      })

    const dishesNow = d3.rollups(selected.wrong, (group) => ({ n: group.length, halls: new Set(group.map((d) => d.dining_hall)).size }), (d) => d.dish_name)
      .sort((a, b) => b[1].n - a[1].n)
      .slice(0, 5)
    const widest = dishesNow[0]?.[1].n ?? 1
    dishList.selectAll("*").remove()
    const items = dishList.selectAll("div").data(dishesNow).join("div").attr("class", "claim-dish")
    items.append("span").attr("class", "claim-dish-name").text(([name]) => name)
    items.append("span").append("span").attr("class", "claim-dish-bar").style("width", ([, d]) => `${(d.n / widest) * 100}%`)
    items.append("span").attr("class", "claim-dish-count").text(([, d]) => `${count(d.n)} listings, ${d.halls} ${d.halls === 1 ? "hall" : "halls"}`)
  }
  show()
  invalidation.then(claim.subscribe(show))
  resetChip(plot, period, 14, right + 6)

  return root.node()
}
