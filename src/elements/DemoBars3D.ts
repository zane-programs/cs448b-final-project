// PLACEHOLDER element, kept as the pattern for a 3D one. Not a design proposal.

import * as d3 from "d3";
import type { SceneSelection } from "../scenegraph/SceneNode";
import { type DemoMark, demoColour } from "./demo-rows";
import { Element3D } from "./Element3D";

const BAR = 0.12; // each bar's width and depth, metres
const SPAN = 0.72; // from the first bar's centre to the last's, metres

/** A row of boxes standing on an anchor, one per datum, as tall as its value. */
export class DemoBars3D extends Element3D<DemoMark[], { hover: string | null; select: string }> {
  private readonly height = d3.scaleLinear([0, 100], [0, 1.2]); // value → metres

  constructor(anchor: SceneSelection) {
    super(anchor, "hover", "select");
  }

  render(rows: DemoMark[]): void {
    // Local +X runs along the counter, to the diner's right; the anchor's point is the middle.
    const x = d3.scalePoint(
      rows.map((d) => d.id),
      [-SPAN / 2, SPAN / 2],
    );

    this.root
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
      .attr("color", demoColour)
      .on("pointerenter", (_event, d) => this.emit("hover", d.id))
      .on("pointerleave", () => this.emit("hover", null))
      .on("click", (_event, d) => this.emit("select", d.id))
      .transition()
      .duration(600)
      .ease(d3.easeCubicOut)
      .attr("x", (d) => x(d.id) ?? 0)
      .attr("height", (d) => this.height(d.value));
  }
}
