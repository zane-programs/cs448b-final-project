// PLACEHOLDER D3 block for the demo explainer (demo-explainer.md). Not a design proposal.
//
// A block is an ordinary D3 component. The explainer calls it as `figure.call(demoDots, scene)`
// on the <figure> that stands where the fence was, every time the explainer itself is called, so
// it is written as a join like any other drawing.

import * as d3 from "d3";
import type { DemoScene } from "./DemoScene";
import { type DemoMark, demoColour } from "./demo-rows";

const WIDTH = 220;
const HEIGHT = 36;
const formatValue = d3.format(".0f");

/** One dot per row, placed along a line by its value. Hovering a dot highlights that row. */
export function demoDots(
  figure: d3.Selection<HTMLElement, unknown, null, undefined>,
  scene: DemoScene,
): void {
  const rows = scene.rows();
  const x = d3.scaleLinear([0, 100], [8, WIDTH - 8]);

  figure
    .selectAll<SVGSVGElement, null>("svg")
    .data([null])
    // The first call makes the <svg> (before the caption the Markdown gave the figure); every
    // later call finds it again.
    .join((enter) => enter.insert("svg", ":first-child").attr("class", "demo-dots"))
    .attr("viewBox", `0 0 ${WIDTH} ${HEIGHT}`)
    .attr("role", "img")
    .attr(
      "aria-label",
      `${rows.length} made-up values, from ${rows.map((d) => formatValue(d.value)).join(", ")}`,
    )
    .selectAll<SVGCircleElement, DemoMark>("circle")
    .data(rows, (d) => d.id)
    .join("circle")
    .attr("cy", HEIGHT / 2)
    .attr("r", (d) => (d.highlighted ? 8 : 5))
    .attr("fill", demoColour)
    .on("pointerenter", (_event, d) => scene.highlight(d.id))
    .on("pointerleave", () => scene.highlight(null))
    .transition()
    .duration(600)
    .attr("cx", (d) => x(d.value));
}
