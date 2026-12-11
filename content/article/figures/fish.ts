import type * as d3 from "d3"
import type { D3Props } from "@/notebook/D3"
import { defineState } from "@/notebook/state"
import { binned, brushPeriod, chart, count, empty, filters, resetChip, timeAxis, tooltip, view } from "../chart"
import type { Fish } from "../data"
import { dishes, FISH, fishDishes, servingDays } from "../data"

export const fishFilters = filters()
export const fishMeasure = defineState<"share" | "amount">("share")

export const fish: D3Props["children"] = async (d3, { width, height, signal, invalidation, reducedMotion }) => {
  const { halls, period } = fishFilters
  const [all, kinds, served] = await Promise.all([dishes.load(signal), fishDishes.load(signal), servingDays.load(signal)])
  const v = view(all, halls.getState(), period.getState())
  const shown = v?.shown.filter((d) => kinds.has(d)) ?? []
  if (!v || shown.length === 0) return empty("No fish dishes for these filters.", height)

  // the menus repeat every four weeks so any bin finer than a month mostly shows that cycle
  const { bin, label, key } = binned(d3.utcMonth, "month", "%b %Y")
  const fish = FISH.filter((f) => shown.some((d) => kinds.get(d) === f.key))
  const keys = fish.map((f) => f.key)

  const ticked = new Set(halls.getState())
  const counts = d3.rollup(v.rows.filter((d) => kinds.has(d)), (group) => group.length, (d) => key(d.date), (d) => kinds.get(d))
  const hallDays = d3.rollup(served.filter((d) => ticked.has(d.dining_hall)), (group) => group.length, (d) => key(d.date))
  const points = bin.range(bin.offset(bin.floor(v.start), -1), bin.offset(v.end, 2)).map((start) => {
    const at = counts.get(+start)
    const days = hallDays.get(+start) ?? 0
    return {
      start,
      date: new Date((+start + +bin.offset(start, 1)) / 2),
      n: d3.sum(at?.values() ?? []),
      days,
      count: (key: Fish) => at?.get(key) ?? 0,
      // times a week at one hall
      rate: (key: Fish) => (days ? ((at?.get(key) ?? 0) * 7) / days : 0),
    }
  })
  type Point = (typeof points)[number]
  const shares = d3.stack<Point, Fish>().keys(keys).value((p, key) => p.count(key)).offset(d3.stackOffsetExpand)(points)
  const stacked = d3.stack<Point, Fish>().keys(keys).value((p, key) => p.rate(key))(points)

  const chartHeight = height - 100
  const margin = { top: 30, right: 12, bottom: 24, left: 40 }
  const bottom = chartHeight - margin.bottom
  const plotWidth = width - margin.left - margin.right
  const x = d3.scaleUtc([v.start, v.end], [margin.left, width - margin.right])
  const yShare = d3.scaleLinear([0, 1], [bottom, margin.top])
  const yRate = d3.scaleLinear([0, d3.max(points, (p) => d3.sum(keys, p.rate)) || 1], [bottom, margin.top]).nice(4)

  const root = chart("Fish dishes by species")
  root.append("div")
    .attr("class", "chart-legend")
    .selectAll("span")
    .data(fish)
    .join("span")
    .style("--swatch", (f) => f.color)
    .text((f) => f.name)
  const plot = root.append("div").attr("class", "chart")
  const svg = plot.append("svg").attr("viewBox", [0, 0, width, chartHeight]).attr("aria-hidden", "true")

  const yAxis = (scale: d3.ScaleLinear<number, number>, format: string) =>
    svg.append("g")
      .attr("transform", `translate(${margin.left},0)`)
      .call(d3.axisLeft(scale).ticks(5, format).tickSize(-plotWidth))
      .call((axis) => axis.select(".domain").remove())
      .call((axis) => axis.selectAll(".tick line").attr("stroke", "var(--color-rule)"))
  const shareAxis = yAxis(yShare, "%")
  const rateAxis = yAxis(yRate, "~g")
  rateAxis.append("text")
    .attr("x", 6)
    .attr("y", margin.top + 14)
    .attr("text-anchor", "start")
    .attr("font-size", 11)
    .attr("fill", "var(--color-ink-soft)")
    .attr("stroke", "var(--color-paper)")
    .attr("stroke-width", 3)
    .attr("paint-order", "stroke")
    .text("times a week at one hall")
  svg.append("g").attr("transform", `translate(0,${bottom})`).call(timeAxis(x, v.days, plotWidth))

  svg.append("clipPath")
    .attr("id", "fish-clip")
    .append("rect")
    .attr("x", margin.left)
    .attr("y", margin.top - 1)
    .attr("width", plotWidth)
    .attr("height", bottom - margin.top + 2)
  const marks = svg.append("g").attr("clip-path", "url(#fish-clip)")
  const bands = marks.append("g")
    .selectAll("path")
    .data(fish)
    .join("path")
    .attr("fill", (f) => f.color)
    .attr("stroke", "var(--color-paper)")
  const lines = marks.append("g")
    .selectAll("path")
    .data(fish)
    .join("path")
    .attr("fill", "none")
    .attr("stroke", (f) => f.color)
    .attr("stroke-width", 2)
    .attr("stroke-linejoin", "round")
  const grid = svg.append("g")
    .selectAll("line")
    .data([0.25, 0.5, 0.75])
    .join("line")
    .attr("x1", margin.left)
    .attr("x2", width - margin.right)
    .attr("y1", (d) => yShare(d))
    .attr("y2", (d) => yShare(d))
    .attr("stroke", "var(--color-paper)")

  // a band is named where a strip as wide as its name fits inside it and is tallest
  const names = svg.append("g").attr("font-size", 12).attr("text-anchor", "middle")
  const spacing = x(points[1].date) - x(points[0].date)
  fish.forEach((f, i) => {
    const wide = f.name.length * 6.5 + 12
    const near = (j: number) => d3.range(points.length).filter((k) => Math.abs(x(points[k].date) - x(points[j].date)) <= wide / 2 + spacing)
    const top = (j: number) => d3.max(near(j), (k) => yShare(shares[i][k][1])) ?? 0
    const base = (j: number) => d3.min(near(j), (k) => (points[k].n > 0 ? yShare(shares[i][k][0]) : 0)) ?? 0
    const room = (j: number) => base(j) - top(j)
    const fits = d3.range(points.length).filter((j) => x(points[j].date) - wide / 2 >= margin.left && x(points[j].date) + wide / 2 <= width - margin.right)
    const best = d3.greatest(fits, room)
    if (best === undefined || room(best) < 18) return
    names.append("text")
      .attr("x", x(points[best].date))
      .attr("y", (base(best) + top(best)) / 2)
      .attr("dy", "0.32em")
      .attr("fill", d3.lab(f.color).l < 52 ? "var(--color-paper)" : "var(--color-ink)")
      .text(f.name)
  })

  const arrillagaFrom = v.rows.find((d) => d.dining_hall === "Arrillaga")?.date
  const othersFrom = v.rows.find((d) => d.dining_hall !== "Arrillaga")?.date
  const soloStart = arrillagaFrom && arrillagaFrom > v.start ? arrillagaFrom : v.start
  const soloEnd = othersFrom && othersFrom < v.end ? othersFrom : v.end
  if (arrillagaFrom && soloStart < soloEnd) {
    svg.append("line")
      .attr("x1", x(soloStart) + 1)
      .attr("x2", x(soloEnd) - 1)
      .attr("y1", margin.top - 8)
      .attr("y2", margin.top - 8)
      .attr("stroke", "var(--color-ink-faint)")
      .attr("stroke-width", 2)
    if (x(soloEnd) - x(soloStart) > 80) {
      svg.append("text")
        .attr("x", x(soloStart))
        .attr("y", margin.top - 14)
        .attr("font-size", 10)
        .attr("fill", "var(--color-ink-faint)")
        .text("Arrillaga only")
    }
    if (soloEnd < v.end) {
      svg.append("line")
        .attr("x1", x(soloEnd))
        .attr("x2", x(soloEnd))
        .attr("y1", margin.top - 8)
        .attr("y2", bottom)
        .attr("stroke", "var(--color-ink)")
        .attr("stroke-dasharray", "3 3")
    }
  }

  // amount goes from the 100% stack to the stack of real heights and lines then drops each band to zero
  const step = { amount: 0, lines: 0 }
  const mix = (from: number, to: number, t: number) => from + (to - from) * t
  function edge(i: number, j: number, side: 0 | 1) {
    const share = yShare(shares[i][j][side])
    const stack = yRate(stacked[i][j][side])
    const line = yRate(side === 0 ? 0 : points[j].rate(keys[i]))
    return step.lines === 0 ? mix(share, stack, step.amount) : mix(stack, line, step.lines)
  }
  function draw() {
    // a bin with no fish dishes has no shares but it does have an amount of zero
    const defined = (p: Point) => (step.amount < 1 ? p.n > 0 : p.days > 0)
    bands
      .attr("d", (f, i) => d3.area<Point>().defined(defined).x((p) => x(p.date)).y0((p, j) => edge(i, j, 0)).y1((p, j) => edge(i, j, 1))(points))
      .attr("fill-opacity", 1 - step.lines)
      .attr("stroke-opacity", 1 - step.lines)
    lines
      .attr("d", (f, i) => d3.line<Point>().defined(defined).x((p) => x(p.date)).y((p, j) => edge(i, j, 1))(points))
      .attr("stroke-opacity", step.lines)
    shareAxis.attr("opacity", 1 - step.amount)
    rateAxis.attr("opacity", step.amount)
    grid.attr("stroke-opacity", 0.45 * (1 - step.amount))
    names.attr("opacity", 1 - step.amount)
  }
  function show(animate: boolean) {
    const amount = fishMeasure.getState() === "amount"
    const to = amount ? 1 : 0
    if (!animate || reducedMotion) {
      svg.interrupt("measure")
      step.amount = step.lines = to
      return draw()
    }
    const tween = (stage: "amount" | "lines") => () => {
      const at = d3.interpolateNumber(step[stage], to)
      return (t: number) => {
        step[stage] = at(t)
        draw()
      }
    }
    svg.transition("measure")
      .duration(650)
      .tween("stage", tween(amount ? "amount" : "lines"))
      .transition()
      .delay(250)
      .duration(650)
      .tween("stage", tween(amount ? "lines" : "amount"))
  }
  show(false)
  const stop = fishMeasure.subscribe(() => show(true))
  invalidation.then(() => {
    stop()
    svg.interrupt("measure")
  })

  const marker = svg.append("line").attr("y1", margin.top).attr("y2", bottom).attr("stroke", "var(--color-ink)").attr("display", "none")
  const tip = tooltip(plot)
  const percent = d3.format(".0%")
  const perWeek = d3.format(".1f")
  brushPeriod(svg, x, [[margin.left, margin.top], [width - margin.right, bottom]], period)
    .on("pointermove", (event) => {
      const [left, top] = d3.pointer(event, svg.node())
      const point = d3.least(points.filter((p) => p.days > 0), (p) => Math.abs(x(p.date) - left))
      if (!point) return
      const amount = fishMeasure.getState() === "amount"
      const served = fish.filter((f) => point.count(f.key) > 0).reverse()
      marker.attr("display", null).attr("x1", x(point.date)).attr("x2", x(point.date))
      tip.show(
        [
          label(point.start),
          ...served.map((f) => (amount ? `${f.name} ${perWeek(point.rate(f.key))} a week` : `${f.name} ${percent(point.count(f.key) / point.n)}`)),
          point.n === 1 ? "1 fish dish" : `${count(point.n)} fish dishes`,
        ],
        x(point.date),
        top,
      )
    })
    .on("pointerleave", () => {
      marker.attr("display", "none")
      tip.hide()
    })
  resetChip(plot, period, 0, margin.right)

  root.append("p").attr("class", "chart-note").text("Fish as the dish only. Fish sauce, anchovy and mixed seafood are not counted.")
  return root.node()
}
