
import type { D3Props } from "@/notebook/D3"
import { defineState } from "@/notebook/state"
import { chart, filters } from "../chart"
import type { Claim } from "../data"
import { CLAIMS, HALLS } from "../data"
import { pileWorld, STRETCH } from "../drop"
import type { Kind, Placed } from "../piles"
import { beside, choose, depth, dishBars, label, light, listings, most, offences, PANE, picture, pilesOf, place, served, tip } from "../piles"
import { claim } from "./claims"

export const pileFilters = filters()
export const pickedIngredient = defineState<string | null>(null)
export const pileInView = defineState<Claim["key"]>("veg")
export const dragPiles = defineState(false)

export const piles: D3Props["children"] = async (d3, { width, signal, invalidation, reducedMotion }) => {
  const { halls, period } = pileFilters
  const data = await offences.load(signal)

  // the full list goes beside the piles where there is room and under them where there is not
  // and a narrow figure shows one pile at a time
  const side = width >= 1100
  const one = width < 560
  const room = side ? width - PANE - 16 : width

  const root = chart("What hides under each label", "heaps split").classed("side", side).classed("one", one).style("--pane", `${PANE}px`)
  // the card repeats the name the cut-out already has for a screen reader
  const card = root.append("div").attr("class", "dish-tip").attr("aria-hidden", "true").attr("hidden", "")
  // the buttons lie over the empty top of the piles and come before the cut-outs in the tab order
  const bar = root.append("div").attr("class", "heap-bar")
  const cells = root.selectAll("div.heap").data(CLAIMS).join("div").attr("class", "heap")
  const boxes = cells.append("div").attr("class", "heap-box")
  const names = cells.append("button")
    .attr("type", "button")
    .attr("class", "heap-name")
    .text((each) => each.name)
    .on("click", (event, each) => claim.setState(each.key))
  const totals = cells.append("div").attr("class", "heap-count")
  // a finger only moves a cut-out once the reader turns that on so a swipe over a pile still scrolls the page
  const grip = bar.append("button").attr("type", "button").attr("class", "heap-drag")
    .on("click", () => dragPiles.setState(!dragPiles.getState()))
  // what the button says lies in one stack so it is as wide as the longest and never changes size
  const words = grip.selectAll("span").data(["Tap here to play around", "Drag them around. Have fun!", "Done dragging"]).join("span")
    .text((text) => text)
  const say = (now: number) => {
    words.attr("aria-hidden", (text, i) => (i === now ? null : "true"))
    grip.attr("data-done", now === 2 ? "" : null)
  }
  // the button stays dark while it says what to do and steps back once that has been read
  let later = 0
  const gripped = () => {
    root.attr("data-drag", dragPiles.getState() ? "" : null)
    clearTimeout(later)
    say(dragPiles.getState() ? 1 : 0)
    if (dragPiles.getState()) later = window.setTimeout(() => say(2), 3000)
  }
  root.attr("data-drag", dragPiles.getState() ? "" : null)
  say(dragPiles.getState() ? 2 : 0)
  invalidation.then(dragPiles.subscribe(gripped))
  invalidation.then(() => clearTimeout(later))
  const pane = root.append("div").attr("class", "dish-panel").attr("role", "status")
  const none = root.append("p").attr("class", "heap-none").text("Nothing to show for these filters.")
  // the boxes are as tall as the whole record needs so a filter never moves the page
  // beside the piles they are also about as tall as the longest list so a click does not either
  const whole = place(data, pilesOf(data, HALLS, period.getInitialState()), room, one)
  const height = (pile: Placed) => Math.max(96, depth(pile) + 28) + STRETCH
  const longest = d3.max(whole.placed, (pile) => d3.max(pile.kinds, (kind) => kind.dishes.length)) ?? 0
  const rowHeight = Math.max(d3.max(whole.placed, (pile) => (pile.wide ? 0 : height(pile))) ?? 96, side ? longest * 20 + 40 : 0)
  const tall = whole.placed.map((pile) => (pile.wide ? height(pile) : rowHeight))
  root.style("--heap-columns", whole.columns)
  cells.data(whole.placed)
    .classed("wide", (pile) => pile.wide)
    .style("grid-column", (pile, i) => (side ? i + 1 : null))
  boxes.style("height", (each, i) => `${tall[i]}px`)
  const worlds = await Promise.all(boxes.nodes().map((box, i) => pileWorld(box, whole.placed[i].width, tall[i], reducedMotion)))
  invalidation.then(() => worlds.forEach((world) => world.stop()))
  let stop = () => {}

  // an arrow on each side moves to the pile before or after and the pile in view outlives a resize
  if (one) {
    const here = () => CLAIMS.findIndex((each) => each.key === pileInView.getState())
    const next = (by: number) => CLAIMS[(here() + by + CLAIMS.length) % CLAIMS.length]
    const arrows = bar.selectAll("button.heap-arrow").data([-1, 1]).join("button")
      .attr("type", "button")
      .attr("class", "heap-arrow")
      .on("click", (event, by) => pileInView.setState(next(by).key))
    arrows.append("svg").attr("viewBox", "0 0 16 16").attr("aria-hidden", "true")
      .append("path").attr("d", (by) => (by < 0 ? "M10 3 5 8l5 5" : "M6 3l5 5-5 5"))
    // the arrow back goes first so the tab order runs left to right
    arrows.filter((by) => by < 0).lower()
    const current = () => {
      cells.attr("hidden", (pile, i) => (i === here() ? null : ""))
      arrows.attr("aria-label", (by) => `${by < 0 ? "Previous" : "Next"} pile, ${next(by).name}`)
    }
    current()
    invalidation.then(pileInView.subscribe(current))
  }

  // runs on every filter change and the cut-outs that stay grow or shrink where they lie
  function draw() {
    const piles = pilesOf(data, halls.getState(), period.getState())
    const { placed } = place(data, piles, room, one)
    const widest = most(piles)

    none.attr("hidden", served(data, halls.getState(), period.getState()) ? "" : null)
    totals.data(placed).text((pile) => listings(pile.total))
    boxes.data(placed).each(function (pile, i) {
      const items = d3.select(this).selectAll<HTMLButtonElement, Kind>("button")
        .data(pile.kinds, (kind) => kind.ingredient)
        .join((enter) => enter.append("button").attr("type", "button").attr("class", "heap-item").call(picture))
        .attr("aria-label", label)
        .style("--w", (kind) => kind.outline.w)
        .style("--h", (kind) => kind.outline.h)
      worlds[i].set(items.nodes(), pile.radii, pile.kinds.map((kind) => kind.outline), pile.spots)
    })

    // a preview only fills the card and the kept ingredient fills the pane with every dish
    const items = root.selectAll<HTMLButtonElement, Kind>("button.heap-item")
    let listed: Kind | null | undefined = null
    stop()
    stop = choose(root, items, pickedIngredient, (kind, preview) => {
      const peek = preview && kind?.key !== pickedIngredient.getState() ? kind : undefined
      card.attr("hidden", peek ? null : "")
      if (peek) {
        tip(card, peek, `Click to chart every dish ${side ? "→" : "↓"}`)
        beside(card.node() as HTMLElement, items.filter((other) => other === peek).node() as HTMLElement, root.node() as HTMLElement)
      }
      if (preview || kind === listed) return
      listed = kind
      light(root, items, kind)
      if (kind) dishBars(pane, kind, widest)
      else pane.html("").append("p").attr("class", "dish-hint").text("Select an ingredient to list every dish.")
    })
    items.on("pointerdown", () => card.attr("hidden", ""))
  }
  draw()
  invalidation.then(halls.subscribe(draw))
  invalidation.then(period.subscribe(draw))
  invalidation.then(() => stop())

  const mark = () => names.attr("aria-pressed", (each) => String(each.key === claim.getState()))
  mark()
  invalidation.then(claim.subscribe(mark))

  return root.node()
}
