// PLACEHOLDER scene, kept as the pattern for a real one. Made-up numbers and lorem ipsum; not a
// design proposal.

import "./demo.css";
import "./demoGauge"; // defines the <demo-gauge> tag used below
import * as d3 from "d3";
import type { Pose } from "../render/Manifest";
import { Scene } from "../Scene";
import makeExplainer from "./demo-explainer.md";
import { type DemoMark, demoColour, makeDemoRows } from "./demo-rows";
import { demoBarChart } from "./demoBarChart";
import { demoRowList } from "./demoRowList";

/** The anchor in scene.json that the bars stand on. Each demo space has one with this id. */
const ANCHOR = "#warmer-1";
const BAR = 0.12; // each bar's width and depth, metres
const SPAN = 0.72; // from the first bar's centre to the last's, metres
const AXIS_X = -SPAN / 2 - 0.14; // where the value axis stands, left of the first bar
/** A small model that the test scene ships; any .glb address works the same way. */
const TRAY = "./scenes/test/meshes/tray.glb";

const formatValue = d3.format(".0f");

/** How near the reader is to the bars, in three steps. */
type Nearness = "far" | "near" | "close";
// The reader's distance in metres goes through a scale, like any other number in D3.
const nearness = d3.scaleThreshold<number, Nearness>([2, 3.5], ["close", "near", "far"]);
const trayColour = d3.scaleOrdinal<Nearness, string>(
  ["far", "near", "close"],
  ["#2b2b2b", "#5a4a2a", "#b8860b"],
);

/**
 * The same made-up rows drawn several times: as boxes standing on a counter in the 3D world, as an
 * SVG chart and a scrolling list in a panel, and inside a Markdown explainer in another. Around
 * them, one of each kind of thing a scene can do:
 *
 *   in the world     boxes joined to rows; a value axis made of <line> and <text>; a caption that
 *                    is an <html> node; a <model> from a .glb file; a tag of this example's own,
 *                    drawn by a shader (demoGauge.ts)
 *   over the view    panels docked at the edges; a chart and a list as selection.call() components;
 *                    a Markdown explainer with a D3 block and links; a line of text placed by CSS
 *   the reader       a guided camera move; the walk's "zone" and "move" events
 *
 * Subclasses only say which space it is in.
 *
 * How it reads, top to bottom: the state is six fields; build() puts the fixed structure in place
 * once and connects what the reader does to the methods that change the state; each of those ends
 * in draw(), which turns the state into rows and joins the rows to every drawing.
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
  /** How near the reader is to the bars. */
  nearness: Nearness = "far";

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
    this.buildOverlay();
    this.buildWorld();

    this.walk.on("zone", (id) => this.arrive(id));
    this.walk.on("move", (pose) => this.stand(pose));
    this.stand(this.walk.pose());
    this.draw();
  }

  /** What is laid over the view. A d3s-panel is docked at an edge by the library's stylesheet. */
  private buildOverlay(): void {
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
    // d3s-scroll: the wheel over the list scrolls it and does not walk. tabindex lets a keyboard
    // scroll it too.
    right.append("ul").attr("class", "demo-row-list d3s-scroll").attr("tabindex", 0);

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
  }

  /**
   * What stands in the 3D world besides the bars. Everything is appended to the anchor's <group>,
   * so positions are metres from the anchor's point: +X along the counter to the reader's right,
   * +Y up out of the surface, +Z toward the reader.
   */
  private buildWorld(): void {
    const anchor = this.world.select(ANCHOR);
    const top = this.barHeight(100);

    // A model from a .glb file, under the bars. It is placed and coloured like any other mark.
    anchor.append("model").attr("class", "demo-tray").attr("href", TRAY).attr("scale", 1.9);

    // A value axis: two <line> nodes and two <text> ticks. They are part of the 3D picture, so a
    // bar in front of them hides them.
    anchor
      .append("line")
      .attr("class", "demo-axis")
      .attr("x1", AXIS_X)
      .attr("x2", AXIS_X)
      .attr("y2", top)
      .attr("stroke", "white")
      .attr("stroke-width", 2);
    anchor
      .selectAll("text.demo-tick")
      .data([0, 100])
      .join("text")
      .attr("class", "demo-tick")
      .text((value) => formatValue(value))
      .attr("x", AXIS_X - 0.03)
      .attr("y", (value) => this.barHeight(value))
      .attr("font-size", 0.06)
      .attr("text-anchor", "end")
      .attr("fill", "white");

    // A tag this example defines itself (demoGauge.ts): a ring drawn by a shader, lying on the
    // counter beside the axis.
    anchor
      .append("demo-gauge")
      .attr("x", AXIS_X - 0.3)
      .attr("y", 0.045)
      .attr("z", 0.02)
      .attr("scale", 0.26)
      .attr("fill", "white");

    // A caption above the bars. An <html> node is placed in metres like a box, and what is inside
    // it is ordinary HTML. size="screen" keeps it facing the reader at the size its CSS says.
    anchor.append("html").attr("class", "demo-caption").attr("y", 1.45).attr("size", "screen");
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

  /**
   * Note how near the reader now stands. "move" fires on every step, so the pose is turned into
   * a state of three values first, and the scene is redrawn only when that value changes.
   */
  private stand(pose: Readonly<Pose>): void {
    const anchor = this.manifest.anchors.find((a) => `#${a.id}` === ANCHOR);
    if (!anchor) return;
    const [x, , z] = anchor.position;
    const now = nearness(Math.hypot(pose.x - x, pose.z - z));
    if (now === this.nearness) return;
    this.nearness = now;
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
    this.drawWorld(rows);
    this.drawOverlay(rows);
  }

  private drawWorld(rows: DemoMark[]): void {
    const anchor = this.world.select(ANCHOR);
    const named = rows.find((d) => d.highlighted) ?? rows.find((d) => d.selected);

    // The bars. The scale is centred on zero because the anchor's point is the middle.
    const x = d3.scalePoint(
      rows.map((d) => d.id),
      [-SPAN / 2, SPAN / 2],
    );
    const { barHeight } = this;
    anchor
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

    // The gauge fills to the named row's value. "u-level" is a uniform of its shader.
    anchor
      .select("demo-gauge")
      .transition()
      .duration(600)
      .attr("u-level", named ? named.value / 100 : 0);

    // The tray's colour follows how near the reader stands.
    anchor.select("model.demo-tray").transition().attr("fill", trayColour(this.nearness));

    anchor
      .select("html.demo-caption")
      .text(named ? `${named.id}: ${formatValue(named.value)}` : "Placeholder bars");
  }

  private drawOverlay(rows: DemoMark[]): void {
    // The same rows, handed to the two components.
    this.overlay.select<SVGSVGElement>("svg.demo-bar-chart").datum(rows).call(this.chart);
    this.overlay.select<HTMLUListElement>("ul.demo-row-list").datum(rows).call(this.list);

    // The explainer: the datum fills its {{values}}, and `this` is handed on to its D3 block.
    const place = this.manifest.anchors.find((anchor) => anchor.id === this.zone);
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
