// PLACEHOLDER scene, kept as the pattern for a real one. Made-up numbers and lorem ipsum; not a
// design proposal.

import "./demo.css";
import * as d3 from "d3";
import { Scene } from "../Scene";
import makeExplainer from "./demo-explainer.md";
import { type DemoMark, demoColour, makeDemoRows } from "./demo-rows";
import { demoBarChart } from "./demoBarChart";
import { demoRowList } from "./demoRowList";

/** The anchor in scene.json that the bars stand on. Each demo space has one with this id. */
const ANCHOR = "#warmer-1";
const BAR = 0.12; // each bar's width and depth, metres
const SPAN = 0.72; // from the first bar's centre to the last's, metres

const formatValue = d3.format(".0f");

/**
 * The same made-up rows drawn several times: as boxes standing on a counter in the 3D world, as an
 * SVG chart and a scrolling list in a panel, and inside a Markdown explainer in another. Around
 * them, one of each kind of thing a scene can do: a caption placed in the world, a button, links
 * in text that move the camera, and a line of text that appears when the reader walks up to the
 * counter. Subclasses only say which space it is in.
 *
 * How it reads, top to bottom: the state is five fields; build() puts the fixed structure on the
 * page once and connects what the reader does to the methods that change the state; each of those
 * ends in draw(), which turns the state into rows and joins the rows to every drawing.
 */
export abstract class DemoScene extends Scene {
  static readonly title = "Placeholder room";

  // ---- State. Read these freely; change them only through the methods further down.
  seed = 0;
  hovered: string | null = null;
  selected: string | null = null;
  /** The id of the anchor whose trigger circle the reader is standing in, if any. */
  zone: string | null = null;
  /** Which section of the explainer is showing. */
  step = 0;

  // ---- Reusable pieces, made and configured the D3 way
  private readonly chart = demoBarChart()
    .on("hover", (id) => this.highlight(id))
    .on("select", (id) => this.select(id));
  private readonly list = demoRowList()
    .on("hover", (id) => this.highlight(id))
    .on("select", (id) => this.select(id));
  // The Markdown file, as a component. A link in its text says "#something"; what that means is
  // decided here: the id of a row is highlighted, the id of a view in scene.json is walked to.
  private readonly explainer = makeExplainer()
    .on("linkenter", (href) => this.highlight(href.slice(1)))
    .on("linkleave", () => this.highlight(null))
    .on("linkclick", (href) => this.goTo(href.slice(1)));
  private readonly barHeight = d3.scaleLinear([0, 100], [0, 1.2]); // value → metres

  // ---- Once: the structure that never changes, and the wiring

  override build(): void {
    // Over the view. A d3s-panel is docked at an edge by the library's stylesheet.
    this.overlay
      .append("div")
      .attr("class", "d3s-panel d3s-top")
      .append("button")
      .attr("type", "button")
      .attr("class", "demo-button")
      .text("New numbers")
      .on("click", () => this.reseed(this.seed + 1));
    const right = this.overlay
      .append("aside")
      .attr("class", "d3s-panel d3s-right")
      .attr("aria-label", "Placeholder chart and rows");
    right.append("svg").attr("class", "demo-bar-chart");
    right.append("ul").attr("class", "demo-row-list d3s-scroll").attr("tabindex", 0); // so that a keyboard can scroll the list

    const left = this.overlay
      .append("aside")
      .attr("class", "d3s-panel d3s-left d3s-scroll")
      .attr("aria-label", "Placeholder explainer")
      .attr("tabindex", 0);
    // aria-live: a screen reader reads the new section when the buttons below change it.
    left.append("div").attr("class", "demo-explainer").attr("aria-live", "polite");
    const steps = left.append("div").attr("class", "demo-steps");
    steps
      .append("button")
      .attr("type", "button")
      .attr("class", "demo-button demo-back")
      .text("Back")
      .on("click", () => this.showStep(this.step - 1));
    steps
      .append("button")
      .attr("type", "button")
      .attr("class", "demo-button demo-next")
      .text("Next")
      .on("click", () => this.showStep(this.step + 1));
    // Not a panel: placed across the lower middle of the view by its own CSS (demo.css).
    this.overlay.append("p").attr("class", "demo-banner").attr("role", "status");

    // In the world: a caption above the bars. An <html> node is placed in metres like a box, and
    // what is inside it is ordinary HTML.
    this.world
      .select(ANCHOR)
      .append("html")
      .attr("class", "demo-caption")
      .attr("y", 1.45)
      .attr("size", "screen"); // faces the reader, and stays the size its CSS says

    this.walk.on("zone", (id) => this.arrive(id));
    this.draw();
  }

  // ---- What can change the state. Setting a value it already has does nothing.

  /** Highlight the row with this id in every drawing; null for none. */
  highlight(id: string | null): void {
    if (id === this.hovered) return;
    this.hovered = id;
    this.draw();
  }

  /** Mark the row with this id as selected; the same id again clears it. */
  select(id: string): void {
    this.selected = id === this.selected ? null : id;
    this.draw();
  }

  /** Draw the rows of another seed: bars enter, exit and change height. */
  reseed(seed: number): void {
    if (seed === this.seed) return;
    this.seed = seed;
    this.draw();
  }

  /** Show another section of the explainer. */
  showStep(step: number): void {
    if (step < 0 || step >= this.explainer.sections || step === this.step) return;
    this.step = step;
    this.draw();
  }

  /** Walk the camera to a view named in scene.json. Any other name is ignored. */
  goTo(view: string): void {
    if (!this.manifest.views.some((v) => v.id === view)) return;
    // A guided move is a D3 transition on the <camera> node: duration and easing are D3's.
    this.camera.transition().duration(900).ease(d3.easeCubicInOut).call(this.walk.to, view);
  }

  /** Note which anchor's trigger circle the reader has walked into; null when they leave. */
  private arrive(zone: string | null): void {
    this.zone = zone;
    this.draw();
  }

  // ---- State → rows → joins. The only place anything is drawn.

  /** The rows as every drawing takes them: the made-up data, plus what the state says of each. */
  rows(): DemoMark[] {
    return makeDemoRows(this.seed).map((d) => ({
      ...d,
      highlighted: d.id === this.hovered,
      selected: d.id === this.selected,
    }));
  }

  private draw(): void {
    const rows = this.rows();

    // 3D: boxes on the counter. An anchor's +X runs along the counter, to the reader's right, and
    // its origin is the anchor's point, so the scale is centred on zero.
    const x = d3.scalePoint(
      rows.map((d) => d.id),
      [-SPAN / 2, SPAN / 2],
    );
    const { barHeight } = this;
    this.world
      .select(ANCHOR)
      .selectAll<d3.BaseType, DemoMark>("box")
      .data(rows, (d) => d.id)
      .join(
        // A new bar starts flat and grows; one that leaves shrinks first.
        (enter) =>
          enter
            .append("box")
            .attr("width", BAR)
            .attr("depth", BAR)
            .attr("height", 0)
            .attr("x", (d) => x(d.id) ?? 0),
        (update) => update,
        (exit) => exit.transition().duration(300).attr("height", 0).remove(),
      )
      .attr("fill", demoColour)
      // The label makes the bar reachable by keyboard and readable by a screen reader, and
      // "focus" is what a keyboard does where a mouse does "pointerenter".
      .attr("aria-label", (d) => `Bar ${d.id}: ${formatValue(d.value)}`)
      .on("pointerenter focus", (_event, d) => this.highlight(d.id))
      .on("pointerleave blur", () => this.highlight(null))
      .on("click", (_event, d) => this.select(d.id))
      .transition()
      .duration(600)
      .ease(d3.easeCubicOut)
      .attr("x", (d) => x(d.id) ?? 0)
      .attr("height", (d) => barHeight(d.value));

    // 2D: the same rows, handed to the two components.
    this.overlay.select<SVGSVGElement>("svg.demo-bar-chart").datum(rows).call(this.chart);
    this.overlay.select<HTMLUListElement>("ul.demo-row-list").datum(rows).call(this.list);

    const named = rows.find((d) => d.highlighted) ?? rows.find((d) => d.selected);
    this.world
      .select("html.demo-caption")
      .text(named ? `${named.id}: ${formatValue(named.value)}` : "Placeholder bars");

    const place = this.manifest.anchors.find((anchor) => anchor.id === this.zone);

    // The explainer: the datum fills its {{values}}, and `this` is handed on to its D3 block.
    this.overlay
      .select<HTMLElement>(".demo-explainer")
      .datum({
        count: rows.length,
        place: place ? `at ${place.label ?? place.id}` : "not at the counter",
        step: this.step + 1,
        steps: this.explainer.sections,
      })
      .call(this.explainer.section(this.step), this);
    this.overlay.select(".demo-back").property("disabled", this.step === 0);
    this.overlay
      .select(".demo-next")
      .property("disabled", this.step === this.explainer.sections - 1);

    this.overlay
      .select(".demo-banner")
      .classed("shown", place !== undefined)
      .text(place ? `You are at: ${place.label ?? place.id}` : "");
  }
}
