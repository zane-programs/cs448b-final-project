// PLACEHOLDER component, kept as the pattern for a reusable piece made of HTML, not SVG. Not a
// design proposal.

import * as d3 from "d3";
import { type DemoMark, demoColour } from "./demo-rows";

const formatValue = d3.format(".0f");

/**
 * A list of the rows as text, one button each. Used like any D3 component:
 *
 *   const list = demoRowList().on("select", (id) => …);
 *   d3.select("ul").datum(rows).call(list);
 *
 * Each row is a real <button>, so the keyboard and screen readers get it without extra code.
 */
export function demoRowList() {
  const events: d3.Dispatch<object> = d3.dispatch("hover", "select");

  function list(selection: d3.Selection<HTMLUListElement, DemoMark[], d3.BaseType, unknown>): void {
    selection.each(function draw(rows) {
      const buttons = d3
        .select(this)
        .selectAll<HTMLLIElement, DemoMark>("li")
        .data(rows, (d) => d.id)
        // What a row is made of is built once, when it enters; only the text and classes change.
        .join((enter) => {
          const item = enter.append("li");
          const button = item.append("button").attr("type", "button").attr("class", "demo-row");
          button.append("strong");
          button.append("span");
          return item;
        })
        .select<HTMLButtonElement>("button") // hands each row's datum down to its button
        .classed("highlighted", (d) => d.highlighted)
        .classed("selected", (d) => d.selected)
        .attr("aria-pressed", (d) => d.selected)
        .style("border-left-color", demoColour)
        .on("pointerenter focus", (_event, d) => events.call("hover", list, d.id))
        .on("pointerleave blur", () => events.call("hover", list, null))
        .on("click", (_event, d) => events.call("select", list, d.id));
      buttons.select("strong").text((d) => `Row ${d.id}`);
      buttons.select("span").text((d) => `Lorem ipsum: ${formatValue(d.value)}`);
    });
  }

  /** "hover" gives the id of the row under the pointer or with the focus, or null; "select" an id. */
  function on(type: "hover", listener: (id: string | null) => void): typeof list;
  function on(type: "select", listener: (id: string) => void): typeof list;
  function on(type: string, listener: (id: string) => void): typeof list {
    events.on(type, listener);
    return list;
  }
  list.on = on;

  return list;
}
