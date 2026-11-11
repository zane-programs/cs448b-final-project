import { select } from "d3";
import type { HtmlSelection } from "../engine/Overlay";

/**
 * One page of the site. A subclass lays the page out with ordinary D3 on `this.root`, composes
 * elements and 3D views on it, and holds the state they share:
 *
 *   class DemoArticle extends Page {
 *     private step = 0;                                   // state: plain fields
 *     private readonly chart: DemoBarChart;               // elements and views
 *     private readonly view: SceneView;
 *
 *     constructor(root: HTMLElement) {
 *       super(root);
 *       const article = this.root.append("article");      // layout: plain D3
 *       this.chart = new DemoBarChart(article.append("figure"));
 *       this.view = new SceneView(article.append("div"));
 *     }
 *
 *     override async build() { …connect events, await this.view.show(DemoRoom), this.draw()… }
 *     private draw() { …state → rows → this.chart.render(rows)… }
 *   }
 *
 * The same two steps as a Scene: the constructor puts everything on the page, and build() does
 * what takes time or needs the rest to exist.
 */
export abstract class Page {
  /** The element the page fills, as a d3 selection. Emptied of whatever the HTML file put in it. */
  readonly root: HtmlSelection;

  constructor(root: HTMLElement) {
    this.root = select(root);
    this.root.selectChildren().remove(); // the static "Loading…" that index.html shows first
  }

  /** Called once, right after the constructor: connect events, load, draw the first time. */
  abstract build(): void | Promise<void>;
}
