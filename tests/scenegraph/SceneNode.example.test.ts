// Proof that the worked placeholder of docs/architecture.md §3.9 type-checks against this
// codebase. `tsc --noEmit`, which is part of `pnpm check`, compiles this file.
//
// Everything between the two rulers is the §3.9 listing as printed, less its `export` (Biome
// forbids exports from test files), and with `ctx.overlay.panel()` used as the d3 selection it now
// returns. Its imports are the ones below, with "../types" spelled "../../src/types" because this
// file is not in src/exhibits/. The listing is not run here, because its SVG half needs a browser
// DOM; what its scene half does is run by SceneNode.test.ts and SceneNode.transitions.test.ts.

import * as d3 from "d3";
import { expectTypeOf, test } from "vitest";
import type { SceneDocument } from "../../src/scenegraph/SceneDocument";
import type { Exhibit, ExhibitContext, ExhibitFactory, FilterValue } from "../../src/types";

/** The one thing §3.9 leaves out. */
function makePlaceholderRows(seed: FilterValue | undefined): Row[] {
  const random = d3.randomLcg(Number(seed) || 0);
  return ["a", "b", "c", "d", "e"].map((id, i) => ({
    id,
    group: i % 2 === 0 ? "even" : "odd",
    value: random() * 100,
  }));
}

// ------------------------------------------------------------------------------------------ §3.9
// biome-ignore format: kept identical to the listing in the spec
interface Row { id: string; group: string; value: number }

// biome-ignore format: kept identical to the listing in the spec
function placeholderBars(ctx: ExhibitContext): Exhibit {
  const height = d3.scaleLinear().domain([0, 100]).range([0, 1.2]); // value → metres
  const colour = d3.scaleOrdinal<string, string>(d3.schemeTableau10);
  const hover = (key: string | null) =>
    ctx.state.set({ hover: key === null ? null : { layer: "bars", key } });

  // 3D: a group on an anchor. Local +Y is the anchor's surface normal.
  const bars = ctx.scene.select("#warmer-1").append("group").attr("class", "bars");
  // 2D: an ordinary SVG chart in a screen panel.
  const svg = ctx.overlay.panel("right").append("svg")
    .attr("width", 240).attr("height", 160);

  function drawData(rows: Row[]) {
    bars.selectAll<d3.BaseType, Row>("box")
      .data(rows, (d) => d.id)
      .join(
        (enter) => enter.append("box")
          .attr("x", (_d, i) => (i - 2) * 0.18)
          .attr("width", 0.12).attr("depth", 0.12).attr("height", 0)
          .on("pointerenter", (_event, d) => hover(d.id))
          .on("pointerleave", () => hover(null)),
        (update) => update,
        (exit) => exit.transition().duration(300).attr("height", 0).remove(),
      )
      .transition().duration(600).ease(d3.easeCubicOut).delay((_d, i) => i * 40)
      .attr("height", (d) => height(d.value));

    const x = d3.scaleBand(rows.map((d) => d.id), [0, 240]).padding(0.2);
    const y = d3.scaleLinear([0, 100], [160, 0]);
    svg.selectAll<SVGRectElement, Row>("rect")
      .data(rows, (d) => d.id)
      .join("rect")
      .attr("x", (d) => x(d.id) ?? 0).attr("width", x.bandwidth())
      .on("pointerenter", (_event, d) => hover(d.id))
      .on("pointerleave", () => hover(null))
      .transition().duration(600)
      .attr("y", (d) => y(d.value)).attr("height", (d) => 160 - y(d.value));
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
// ------------------------------------------------------------------------------------------ §3.9

test("the §3.9 placeholder is an exhibit, and ctx.scene is a SceneDocument's selection", () => {
  expectTypeOf(placeholderBars).toExtend<ExhibitFactory>();
  expectTypeOf<SceneDocument["selection"]>().toEqualTypeOf<ExhibitContext["scene"]>();
});
