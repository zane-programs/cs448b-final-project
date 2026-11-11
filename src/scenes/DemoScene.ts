// PLACEHOLDER scene, kept as the pattern for a real one. Made-up numbers; not a design proposal.

import * as d3 from "d3";
import { DemoBarChart } from "../elements/DemoBarChart";
import { DemoBars3D } from "../elements/DemoBars3D";
import { DemoRowList } from "../elements/DemoRowList";
import { type DemoMark, makeDemoRows } from "../elements/demo-rows";
import type { Vec3 } from "../scenegraph/Manifest";
import { Scene, type Stage } from "./Scene";

/** The anchor in scene.json that the bars stand on. Each demo space has one with this id. */
const ANCHOR = "warmer-1";

const formatValue = d3.format(".0f");

/**
 * The same made-up rows drawn three times: as boxes on a counter, as an SVG chart in a panel, and
 * as a scrolling list of text in another. Around them, one of each kind of thing a scene can lay
 * over the 3D view: a caption that stays over a point in the room, a button in a panel, and a line
 * of text in the free layer that appears when the reader walks up to the counter. Subclasses only
 * say which space it is in.
 *
 * How it works, top to bottom: the state is four fields; the elements are built on their parents;
 * build() connects what the reader does to the methods that change the state; each of those ends
 * in draw(), which turns the state into rows and hands the rows to every element.
 */
export abstract class DemoScene extends Scene<{ hover: string | null }> {
  // ---- State. Read these freely; change them only through the methods further down.
  seed = 0;
  hovered: string | null = null;
  selected: string | null = null;
  /** The id of the anchor whose trigger circle the reader is standing in, if any. */
  zone: string | null = null;

  // ---- Elements, each on its parent
  readonly bars = new DemoBars3D(this.anchor(ANCHOR));
  readonly chart = new DemoBarChart(this.panel("right"));
  readonly list = new DemoRowList(this.panel("left"));
  private readonly caption = this.label(aboveAnchor(this.manifest.anchors, 1.35)).attr(
    "class",
    "demo-caption",
  );
  private readonly reseedButton = this.panel("top")
    .append("button")
    .attr("type", "button")
    .attr("class", "demo-button")
    .text("New numbers");
  private readonly banner = this.layer().append("p").attr("class", "demo-banner");

  constructor(stage: Stage) {
    super(stage, "hover");
  }

  override build(): void {
    this.bars.on("hover", (id) => this.highlight(id)).on("select", (id) => this.select(id));
    this.chart.on("hover", (id) => this.highlight(id)).on("select", (id) => this.select(id));
    this.list.on("hover", (id) => this.highlight(id)).on("select", (id) => this.select(id));
    this.nav.on("zone", (zone) => this.enterZone(zone));
    this.reseedButton.on("click", () => this.reseed(this.seed + 1));
    this.draw();
  }

  // ---- What can change the state. Setting a value it already has does nothing.

  /** Highlight the row with this id in both drawings; null for none. Announces "hover". */
  highlight(id: string | null): void {
    if (id === this.hovered) return;
    this.hovered = id;
    this.draw();
    this.emit("hover", id);
  }

  /** Mark the row with this id as selected; the same id again clears it. */
  select(id: string): void {
    this.selected = id === this.selected ? null : id;
    this.draw();
  }

  /** Note which anchor's trigger circle the reader has walked into; null when they leave. */
  private enterZone(zone: string | null): void {
    this.zone = zone;
    this.draw();
  }

  /** Draw the rows of another seed: bars enter, exit and change height. */
  reseed(seed: number): void {
    if (seed === this.seed) return;
    this.seed = seed;
    this.draw();
  }

  // ---- State → data → joins. The only place anything is drawn.

  private draw(): void {
    const rows: DemoMark[] = makeDemoRows(this.seed).map((d) => ({
      ...d,
      highlighted: d.id === this.hovered,
      selected: d.id === this.selected,
    }));
    this.bars.render(rows);
    this.chart.render(rows);
    this.list.render(rows);

    const named = rows.find((d) => d.highlighted) ?? rows.find((d) => d.selected);
    this.caption.text(named ? `${named.id}: ${formatValue(named.value)}` : "Placeholder bars");

    const place = this.manifest.anchors.find((anchor) => anchor.id === this.zone);
    this.banner
      .classed("shown", place !== undefined)
      .text(place ? `You are at: ${place.label ?? place.id}` : "");
  }
}

/** The point `height` metres above the demo anchor, in world coordinates. */
function aboveAnchor(anchors: { id: string; position: Vec3 }[], height: number): Vec3 {
  const anchor = anchors.find((a) => a.id === ANCHOR);
  if (!anchor) throw new Error(`scene.json has no anchor "${ANCHOR}"`);
  const [x, y, z] = anchor.position;
  return [x, y + height, z];
}
