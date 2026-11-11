// PLACEHOLDER exhibit. Not a design proposal.
//
// The worked example of docs/architecture.md §3.9: five bars on the test scene's anchor
// "warmer-1" and the same five as an SVG chart in the right-hand panel, both drawn from the state.
// Two additions to the listing: makePlaceholderRows, which §3.9 leaves out, and a click on a bar
// selecting it, which the browser smoke tests use (e2e/smoke.spec.ts).

import * as d3 from "d3";
import type { Exhibit, ExhibitContext, FilterValue } from "../types";

interface Row {
  id: string;
  group: string;
  value: number;
}

/** Five rows whose values depend only on `filters.seed`, between 20 and 100. */
function makePlaceholderRows(seed: FilterValue | undefined): Row[] {
  const random = d3.randomLcg(Number(seed) || 0);
  return ["a", "b", "c", "d", "e"].map((id, i) => ({
    id,
    group: i % 2 === 0 ? "even" : "odd",
    value: 20 + random() * 80,
  }));
}

export function placeholderBars(ctx: ExhibitContext): Exhibit {
  const height = d3.scaleLinear().domain([0, 100]).range([0, 1.2]); // value → metres
  const colour = d3.scaleOrdinal<string, string>(d3.schemeTableau10);
  const hover = (key: string | null) =>
    ctx.state.set({ hover: key === null ? null : { layer: "bars", key } });
  const select = (key: string) => ctx.state.set({ selection: { layer: "bars", key } });

  // 3D: a group on an anchor. Local +Y is the anchor's surface normal.
  const bars = ctx.scene.select("#warmer-1").append("group").attr("class", "bars");
  // 2D: an ordinary SVG chart in a screen panel.
  const svg = d3
    .select(ctx.overlay.panel("right"))
    .append("svg")
    .attr("width", 240)
    .attr("height", 160);

  function drawData(rows: Row[]) {
    bars
      .selectAll<d3.BaseType, Row>("box")
      .data(rows, (d) => d.id)
      .join(
        (enter) =>
          enter
            .append("box")
            .attr("x", (_d, i) => (i - 2) * 0.18)
            .attr("width", 0.12)
            .attr("depth", 0.12)
            .attr("height", 0)
            .on("pointerenter", (_event, d) => hover(d.id))
            .on("pointerleave", () => hover(null))
            .on("click", (_event, d) => select(d.id)),
        (update) => update,
        (exit) => exit.transition().duration(300).attr("height", 0).remove(),
      )
      .transition()
      .duration(600)
      .ease(d3.easeCubicOut)
      .delay((_d, i) => i * 40)
      .attr("height", (d) => height(d.value));

    const x = d3
      .scaleBand(
        rows.map((d) => d.id),
        [0, 240],
      )
      .padding(0.2);
    const y = d3.scaleLinear([0, 100], [160, 0]);
    svg
      .selectAll<SVGRectElement, Row>("rect")
      .data(rows, (d) => d.id)
      .join("rect")
      .attr("x", (d) => x(d.id) ?? 0)
      .attr("width", x.bandwidth())
      .on("pointerenter", (_event, d) => hover(d.id))
      .on("pointerleave", () => hover(null))
      .on("click", (_event, d) => select(d.id))
      .transition()
      .duration(600)
      .attr("y", (d) => y(d.value))
      .attr("height", (d) => 160 - y(d.value));
  }

  function drawHover(key: string | null) {
    const fill = (d: Row) => (d.id === key ? "white" : colour(d.group));
    bars.selectAll<d3.BaseType, Row>("box").attr("color", fill);
    svg.selectAll<SVGRectElement, Row>("rect").attr("fill", fill);
  }

  return {
    update(state, prev) {
      if (state.filters !== prev?.filters) drawData(makePlaceholderRows(state.filters.seed));
      drawHover(state.hover?.key ?? null);
    },
  };
}
