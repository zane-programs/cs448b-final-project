import type { Vec2 } from "../scenegraph/Manifest";
import { type AnySelection, BaseElement } from "./BaseElement";

/**
 * An element drawn with SVG or HTML: a chart, a legend, a block of text. Units are CSS pixels.
 *
 * By default the root is an <svg> whose viewBox is `width` × `height`. A subclass lays its marks
 * out in those fixed numbers, and the browser scales the drawing to whatever box the page gives
 * it, so there is no resize code. Pass `tag` for a root that is not an <svg> ("g" inside another
 * element's <svg>, "div" for HTML); `width` and `height` then only describe the element to its
 * own render().
 */
export abstract class Element2D<
  Data,
  Events extends Record<string, unknown> = Record<never, never>,
> extends BaseElement<Data, Events> {
  readonly width: number;
  readonly height: number;

  constructor(
    parent: AnySelection,
    options: { tag?: string; width?: number; height?: number } = {},
    ...eventNames: (keyof Events & string)[]
  ) {
    const { tag = "svg", width = 320, height = 200 } = options;
    super(parent, tag, ...eventNames);
    this.width = width;
    this.height = height;
    if (tag === "svg") this.root.attr("viewBox", `0 0 ${width} ${height}`);
  }

  /** Shift the element from where its parent would put it, in pixels. */
  moveTo([x, y]: Vec2): this {
    this.root.style("transform", `translate(${x}px, ${y}px)`);
    return this;
  }
}
