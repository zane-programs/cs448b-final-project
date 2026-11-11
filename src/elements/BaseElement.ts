import type * as d3 from "d3";
import { Emitter } from "../engine/Emitter";

/**
 * Any d3 selection: of HTML or SVG elements, or of scene nodes. d3's typings do not let a
 * selection of one element type stand in for another, so "any selection" has to be spelled out.
 */
// biome-ignore lint/suspicious/noExplicitAny: see above; this is how d3's own typings say it
export type AnySelection = d3.Selection<any, any, any, any>;

/**
 * One visual thing, on the page or in the 3D scene: a chart, a row of bars on a counter, a legend.
 * Write a subclass of Element2D or Element3D, not of this.
 *
 * An element owns exactly one node, `root`, which it appends to the parent it is given; everything
 * it draws goes inside. It keeps no state: render(data) is a D3 join, and what the marks look like
 * depends only on the data bound to them. What the reader does comes back out as events.
 *
 *   const bars = new Bars(parent);          // appends its root to `parent`
 *   bars.render(rows);                      // data goes down
 *   bars.on("hover", (id) => …);            // events come up
 *
 * `Data` is what render() takes. `Events` maps each event name to the value its listeners get.
 */
export abstract class BaseElement<
  Data,
  Events extends Record<string, unknown> = Record<never, never>,
> extends Emitter<Events> {
  /** The node this element owns, as a d3 selection. Start every join from here. */
  readonly root: d3.Selection<d3.BaseType, unknown, null, undefined>;

  constructor(parent: AnySelection, tag: string, ...eventNames: (keyof Events & string)[]) {
    super(...eventNames);
    this.root = parent.append(tag);
  }

  /** Draw `data`. Call it again whenever the data changes; the join works out what changed. */
  abstract render(data: Data): void;

  /** Take the element, and everything it drew, off the page or out of the scene. */
  remove(): void {
    this.root.remove();
  }
}
