// PLACEHOLDER element, kept as the pattern for one made of HTML. Not a design proposal.

import * as d3 from "d3";
import type { AnySelection } from "./BaseElement";
import { type DemoMark, demoColour } from "./demo-rows";
import { Element2D } from "./Element2D";

const formatValue = d3.format(".0f");
const FILLER = "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor.";

/**
 * The same rows as a list of text: a pane with more in it than fits, which scrolls by itself
 * (.demo-row-list in base.css). An element need not be a chart; this one is plain HTML, drawn by
 * the same kind of join and linked to the others through the same events.
 */
export class DemoRowList extends Element2D<DemoMark[], { hover: string | null; select: string }> {
  constructor(parent: AnySelection) {
    super(parent, { tag: "div" }, "hover", "select");
    this.root.attr("class", "demo-row-list");
  }

  render(rows: DemoMark[]): void {
    const items = this.root
      .selectAll<HTMLElement, DemoMark>(".demo-row")
      .data(rows, (d) => d.id)
      .join((enter) => {
        const item = enter.append("div").attr("class", "demo-row");
        item.append("strong");
        item.append("p").text(FILLER);
        return item;
      })
      .classed("highlighted", (d) => d.highlighted)
      .classed("selected", (d) => d.selected)
      .style("border-left-color", demoColour)
      .on("pointerenter", (_event, d) => this.emit("hover", d.id))
      .on("pointerleave", () => this.emit("hover", null))
      .on("click", (_event, d) => this.emit("select", d.id));

    // select() hands each row's datum down to its heading.
    items.select("strong").text((d) => `Row ${d.id}: ${formatValue(d.value)}`);
  }
}
