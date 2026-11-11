import type { AnySelection } from "./BaseElement";
import { Element2D } from "./Element2D";

/** One block in the column, and whether it is the step the reader has reached. */
export interface Step {
  /** The block's content: plain text, or HTML (emphasis, links, an image). Written by the author. */
  html: string;
  active: boolean;
}

/**
 * A column of text blocks that scroll past something that stays put (a chart, a 3D view), and
 * announce "step" with a block's index when that block reaches the middle of the window.
 *
 * It only draws the blocks and reports where the reader is. What a step means is up to the page:
 * the page listens for "step", changes its own state, and redraws (see DemoArticle).
 *
 * A block's content is written once, when the block is first drawn; later renders only move the
 * "active" class. So a page may append to a block, a chart for instance, and it stays:
 *   new DemoBarChart(steps.root.select(".scroll-step:nth-child(2)"))
 */
export class ScrollSteps extends Element2D<Step[], { step: number }> {
  private readonly observer: IntersectionObserver;

  constructor(parent: AnySelection) {
    super(parent, { tag: "div" }, "step");
    this.root.attr("class", "scroll-steps");

    // The margins shrink the observed area to a line across the middle of the window, so a block
    // "intersects" exactly while it straddles that line.
    this.observer = new IntersectionObserver(
      (entries) => {
        const blocks = this.root.selectAll<HTMLElement, Step>(".scroll-step").nodes();
        for (const entry of entries) {
          if (entry.isIntersecting) this.emit("step", blocks.indexOf(entry.target as HTMLElement));
        }
      },
      { rootMargin: "-50% 0px -50% 0px" },
    );
  }

  render(steps: Step[]): void {
    const observer = this.observer;
    this.root
      .selectAll<HTMLElement, Step>(".scroll-step")
      .data(steps, (d) => d.html)
      .join(
        (enter) =>
          enter
            .append("div")
            .attr("class", "scroll-step")
            .html((d) => d.html)
            .each(function watch() {
              observer.observe(this);
            }),
        (update) => update,
        (exit) =>
          exit
            .each(function unwatch() {
              observer.unobserve(this);
            })
            .remove(),
      )
      .classed("active", (d) => d.active);
  }

  override remove(): void {
    this.observer.disconnect();
    super.remove();
  }
}
