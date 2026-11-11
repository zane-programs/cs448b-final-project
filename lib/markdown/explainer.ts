// A Markdown explainer in the browser (agents/d3-scene.md §6). By the time this runs the Markdown
// is already HTML (compile.ts did that during the build); this file puts it on the page and keeps
// its three live parts current: {{values}}, links, and D3 blocks.
//
// It is a component in D3's own style, like the placeholder chart in lib/examples/:
//
//   import intro from "./intro.md";
//
//   const explainer = intro()
//       .on("linkclick", (href) => …);            // "#counter" for [the counter](#counter)
//
//   overlay.select(".explainer")
//       .datum({ count: rows.length })            // fills {{count}}
//       .call(explainer.section(step), scene);    // `scene` is handed on to every block
//
// Call it again whenever the datum, the section or anything a block draws has changed.

import * as d3 from "d3";

/** A d3 selection of one element of the page. */
type FigureSelection = d3.Selection<HTMLElement, unknown, null, undefined>;

/**
 * A D3 block: an ordinary component, called as `figure.call(block, ...args)` on the <figure> that
 * stands where its fence was. The figure carries the explainer's datum. The extra arguments are
 * whatever was passed to `.call(explainer, …)`, usually the scene.
 */
// biome-ignore lint/suspicious/noExplicitAny: each block declares the arguments it expects
export type Block = (figure: FigureSelection, ...args: any[]) => void;

/** The object a `.md` import makes: call it through selection.call(). */
export type Explainer = ReturnType<typeof explainer>;

/**
 * Makes an explainer from its sections (HTML, one string each) and the blocks its fences import.
 * A project does not call this itself: `import intro from "./intro.md"` gives a function that does.
 */
export function explainer(sections: string[], blocks: Record<string, Block>) {
  let shown: number | null = null; // the one section on show; null shows them all
  const events: d3.Dispatch<object> = d3.dispatch("linkenter", "linkleave", "linkclick");

  // biome-ignore lint/suspicious/noExplicitAny: any selection of an HTML element will do
  function render(selection: d3.Selection<any, any, any, any>, ...args: unknown[]): void {
    selection.each(function draw(this: HTMLElement, datum: unknown) {
      const root = d3.select(this);

      // One <section> per section. Its HTML is written once, when it enters, so whatever a block
      // has drawn inside it is still there on the next call.
      const section = root
        .selectAll<HTMLElement, string>("section.d3s-section")
        .data(sections)
        .join((enter) =>
          enter
            .append("section")
            .attr("class", "d3s-section")
            .html((html) => html),
        )
        // `hidden` takes a section off the screen and out of what a screen reader reads.
        .property("hidden", (_html, i) => shown !== null && i !== shown);

      // {{name}}: filled from the datum bound to the explainer's element.
      const values = (datum ?? {}) as Record<string, unknown>;
      root.selectAll<HTMLElement, unknown>("[data-value]").text(function fill() {
        const value = values[this.dataset.value ?? ""];
        return value === null || value === undefined ? "" : String(value);
      });

      // Links to "#something" are for the scene, not for the browser's address bar. Focus from the
      // keyboard counts as the pointer entering, so both kinds of reader get the same events.
      const hrefOf = (link: HTMLAnchorElement) => link.getAttribute("href") ?? "";
      root
        .selectAll<HTMLAnchorElement, unknown>('a[href^="#"]')
        .on("pointerenter focus", function enter() {
          events.call("linkenter", render, hrefOf(this));
        })
        .on("pointerleave blur", function leave() {
          events.call("linkleave", render, hrefOf(this));
        })
        .on("click", function click(event: MouseEvent) {
          event.preventDefault();
          events.call("linkclick", render, hrefOf(this));
        });

      // D3 blocks, in the sections on show. Each <figure> gets the explainer's datum and is handed
      // to its block the way any component is: figure.call(block, ...args).
      section
        .filter((_html, i) => shown === null || i === shown)
        .selectAll<HTMLElement, unknown>("figure[data-block]")
        .each(function drawBlock() {
          const name = this.dataset.block ?? "";
          const block = blocks[name];
          if (!block) throw new Error(`the explainer has no block called "${name}"`);
          d3.select(this)
            .datum(datum)
            .call(block, ...args);
        });
    });
  }

  /** How many sections the file has (it is split at lines of ---). */
  render.sections = sections.length;

  /** Show only section `index` (the first is 0); null shows them all, which is the default. */
  render.section = (index: number | null) => {
    shown = index;
    return render;
  };

  /**
   * "linkenter", "linkleave" and "linkclick" give the href of a link such as [text](#counter):
   * the string "#counter". What it means is up to the scene.
   */
  render.on = (
    type: "linkenter" | "linkleave" | "linkclick" | (string & {}),
    listener: ((href: string) => void) | null,
  ) => {
    events.on(type, listener);
    return render;
  };

  return render;
}
