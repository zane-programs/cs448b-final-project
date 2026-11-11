// PLACEHOLDER component, kept as the pattern for a reusable 2D chart. Not a design proposal.

import * as d3 from "d3";
import { type DemoMark, demoColour } from "./demo-rows";

const MARGIN = { top: 8, right: 8, bottom: 22, left: 30 };
const formatValue = d3.format(".0f");

/**
 * An ordinary SVG bar chart, written the way D3's own components are (d3.axisLeft, d3.brush): a
 * factory returns a function you hand to selection.call(), configured by chained methods.
 *
 *   const chart = demoBarChart().width(240).on("hover", (id) => …);
 *   d3.select("svg").datum(rows).call(chart);       // call it again whenever rows change
 *
 * The component keeps no data. Everything it draws comes from the rows bound to the <svg>, so
 * calling it again with new rows is the whole update: the joins work out what changed.
 */
export function demoBarChart() {
  let width = 240;
  let height = 160;
  // What the reader does comes back out through .on(), as on d3.brush().
  const events: d3.Dispatch<object> = d3.dispatch("hover", "select");

  function chart(selection: d3.Selection<SVGSVGElement, DemoMark[], d3.BaseType, unknown>): void {
    selection.each(function draw(rows) {
      // The drawing is laid out in width × height; the browser scales the viewBox to the space
      // the page gives the <svg>, so there is no resize code.
      const svg = d3
        .select(this)
        .attr("viewBox", `0 0 ${width} ${height}`)
        // A group with a name, not role="img": the bars inside are controls a keyboard reaches.
        .attr("role", "group")
        .attr("aria-label", `Placeholder bar chart of ${rows.length} made-up values`);

      const x = d3
        .scaleBand(
          rows.map((d) => d.id),
          [MARGIN.left, width - MARGIN.right],
        )
        .padding(0.2);
      const y = d3.scaleLinear([0, 100], [height - MARGIN.bottom, MARGIN.top]);

      // One <g> per axis. .data([null]).join("g") makes it on the first call and finds it again
      // on every later one.
      svg
        .selectAll<SVGGElement, null>("g.y-axis")
        .data([null])
        .join("g")
        .attr("class", "y-axis")
        .attr("aria-hidden", "true") // the bars' labels already say the values
        .attr("transform", `translate(${MARGIN.left}, 0)`)
        .call(d3.axisLeft(y).ticks(4));
      svg
        .selectAll<SVGGElement, null>("g.x-axis")
        .data([null])
        .join("g")
        .attr("class", "x-axis")
        .attr("aria-hidden", "true")
        .attr("transform", `translate(0, ${height - MARGIN.bottom})`)
        .call(d3.axisBottom(x).tickSizeOuter(0));

      svg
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
              .attr("height", 0)
              // A bar is a button: Tab reaches it, and Enter or Space selects it.
              .attr("role", "button")
              .attr("tabindex", 0),
          (update) => update,
          (exit) => exit.transition().duration(300).attr("y", y(0)).attr("height", 0).remove(),
        )
        .attr("fill", demoColour)
        .attr("aria-label", (d) => `Bar ${d.id}: ${formatValue(d.value)}`)
        .attr("aria-pressed", (d) => d.selected)
        .on("pointerenter focus", (_event, d) => events.call("hover", chart, d.id))
        .on("pointerleave blur", () => events.call("hover", chart, null))
        .on("click", (_event, d) => events.call("select", chart, d.id))
        .on("keydown", (event: KeyboardEvent, d) => {
          if (event.key !== "Enter" && event.key !== " ") return;
          event.preventDefault(); // Space would otherwise scroll
          events.call("select", chart, d.id);
        })
        .transition()
        .duration(600)
        .ease(d3.easeCubicOut)
        .attr("x", (d) => x(d.id) ?? 0)
        .attr("width", x.bandwidth())
        .attr("y", (d) => y(d.value))
        .attr("height", (d) => y(0) - y(d.value));
    });
  }

  /** The size the chart is laid out in, in the viewBox's units. */
  chart.width = (value: number) => {
    width = value;
    return chart;
  };
  chart.height = (value: number) => {
    height = value;
    return chart;
  };

  /** "hover" gives the id of the bar under the pointer or with the focus, or null; "select" an id. */
  function on(type: "hover", listener: (id: string | null) => void): typeof chart;
  function on(type: "select", listener: (id: string) => void): typeof chart;
  function on(type: string, listener: (id: string) => void): typeof chart {
    events.on(type, listener);
    return chart;
  }
  chart.on = on;

  return chart;
}
