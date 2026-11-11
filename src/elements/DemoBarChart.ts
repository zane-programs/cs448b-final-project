// PLACEHOLDER element, kept as the pattern for a 2D one. Not a design proposal.

import * as d3 from "d3";
import type { AnySelection } from "./BaseElement";
import { type DemoMark, demoColour } from "./demo-rows";
import { Element2D } from "./Element2D";

const MARGIN = { top: 8, right: 8, bottom: 22, left: 30 };

/** An ordinary SVG bar chart of the same rows DemoBars3D draws. */
export class DemoBarChart extends Element2D<DemoMark[], { hover: string | null; select: string }> {
  private readonly y: d3.ScaleLinear<number, number>;
  private readonly bars: d3.Selection<SVGGElement, unknown, null, undefined>;
  private readonly xAxis: d3.Selection<SVGGElement, unknown, null, undefined>;

  constructor(parent: AnySelection) {
    super(parent, { width: 240, height: 160 }, "hover", "select");
    this.root.attr("class", "demo-bar-chart").attr("role", "img");
    this.y = d3.scaleLinear([0, 100], [this.height - MARGIN.bottom, MARGIN.top]);

    // What never changes is drawn once, here: the value axis and the two layers.
    this.root
      .append("g")
      .attr("transform", `translate(${MARGIN.left}, 0)`)
      .call(d3.axisLeft(this.y).ticks(4));
    this.xAxis = this.root
      .append("g")
      .attr("transform", `translate(0, ${this.height - MARGIN.bottom})`);
    this.bars = this.root.append("g");
  }

  render(rows: DemoMark[]): void {
    const x = d3
      .scaleBand(
        rows.map((d) => d.id),
        [MARGIN.left, this.width - MARGIN.right],
      )
      .padding(0.2);
    const y = this.y;

    this.root.attr("aria-label", `Placeholder bar chart of ${rows.length} made-up values`);
    this.xAxis.call(d3.axisBottom(x).tickSizeOuter(0));

    this.bars
      .selectAll<SVGRectElement, DemoMark>("rect")
      .data(rows, (d) => d.id)
      .join(
        // A new bar starts with no height, on the baseline, and grows; one that leaves shrinks.
        (enter) =>
          enter
            .append("rect")
            .attr("x", (d) => x(d.id) ?? 0)
            .attr("width", x.bandwidth())
            .attr("y", y(0))
            .attr("height", 0),
        (update) => update,
        (exit) => exit.transition().duration(300).attr("y", y(0)).attr("height", 0).remove(),
      )
      .attr("fill", demoColour)
      .on("pointerenter", (_event, d) => this.emit("hover", d.id))
      .on("pointerleave", () => this.emit("hover", null))
      .on("click", (_event, d) => this.emit("select", d.id))
      .transition()
      .duration(600)
      .ease(d3.easeCubicOut)
      .attr("x", (d) => x(d.id) ?? 0)
      .attr("width", x.bandwidth())
      .attr("y", (d) => y(d.value))
      .attr("height", (d) => y(0) - y(d.value));
  }
}
