// PLACEHOLDER page, kept as the pattern for a real one. Lorem ipsum and made-up numbers; not a
// design proposal.

import "../styles/article.css";
import type { AnySelection } from "../elements/BaseElement";
import { DemoBarChart } from "../elements/DemoBarChart";
import { type DemoMark, makeDemoRows } from "../elements/demo-rows";
import { ScrollSteps, type Step } from "../elements/ScrollSteps";
import { SceneView } from "../engine/SceneView";
import { DemoRoom } from "../scenes/DemoRoom";
import { Page } from "./Page";

const LOREM = [
  "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.",
  "Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum.",
  "Sed ut perspiciatis unde omnis iste natus error sit voluptatem accusantium doloremque laudantium, totam rem aperiam, eaque ipsa quae ab illo inventore veritatis et quasi architecto beatae vitae dicta sunt explicabo.",
];

/** What each scroll step says (HTML), and where the hall's camera goes when the reader reaches it. */
const STEPS = [
  {
    html: "<strong>Step one.</strong> Lorem ipsum dolor sit amet: the room from where you come in.",
    view: "start",
  },
  {
    html: "<strong>Step two.</strong> Consectetur adipiscing elit: <em>closer</em>, and the numbers change.",
    view: "counter",
  },
  {
    html: "<strong>Step three.</strong> Sed do eiusmod tempor: from the side, with new numbers again.",
    view: "side",
  },
];

/**
 * An article with a chart in the text and a 3D view that stays put while steps of text scroll
 * past it.
 *
 * How it works, top to bottom: the state is two fields; the constructor lays the page out with
 * plain D3 and builds the elements on it; build() connects what the reader does to the methods
 * that change the state, then loads the hall; every change ends in draw(), which turns the state
 * into data for each element. The hall is a scene with state of its own, so the page tells it
 * what to show (reseed, highlight, fly) and listens to what happens in it ("hover").
 */
export class DemoArticle extends Page {
  // ---- State
  private step = 0;
  private hovered: string | null = null;

  // ---- Elements and views, built in the constructor
  private readonly chart: DemoBarChart;
  private readonly steps: ScrollSteps;
  private readonly view: SceneView;
  /** The scene in the hall view; null until it has loaded. */
  private room: DemoRoom | null = null;

  constructor(root: HTMLElement) {
    super(root);
    const article = this.root.attr("class", "article-page").append("article");

    article.append("h1").text("Lorem ipsum dolor sit amet");
    article.append("p").attr("class", "article-note").text("Placeholder page: made-up numbers.");
    paragraphs(article, LOREM.slice(0, 2));

    // A chart in the ordinary flow of the text.
    const figure = article.append("figure");
    this.chart = new DemoBarChart(figure);
    figure.append("figcaption").text("Fig. 1. Placeholder values; hover a bar.");

    // The hall stays in view while the steps scroll over it.
    const scrolly = article.append("section").attr("class", "scrolly");
    this.view = new SceneView(scrolly.append("div").attr("class", "scrolly-view"), {
      enterPanel: false, // the steps introduce the scene; a click on it lets the reader walk
    });
    this.steps = new ScrollSteps(scrolly);

    paragraphs(article, LOREM.slice(2));
  }

  override async build(): Promise<void> {
    this.chart.on("hover", (id) => this.highlight(id));
    this.steps.on("step", (step) => this.goTo(step));
    this.draw(); // the text and the chart are complete before the hall has loaded

    this.room = await this.view.show(DemoRoom);
    this.room.on("hover", (id) => this.highlight(id));
    this.draw();
  }

  // ---- What can change the state. Setting a value it already has does nothing.

  private highlight(id: string | null): void {
    if (id === this.hovered) return;
    this.hovered = id;
    this.draw();
  }

  private goTo(step: number): void {
    if (step === this.step) return;
    this.step = step;
    this.draw();
    const view = STEPS[step]?.view;
    if (view) this.room?.nav.flyTo(view);
  }

  // ---- State → data → joins

  private draw(): void {
    // Each step shows the rows of its own seed, in the article's chart and in the hall alike.
    const rows: DemoMark[] = makeDemoRows(this.step).map((d) => ({
      ...d,
      highlighted: d.id === this.hovered,
      selected: false,
    }));
    this.chart.render(rows);

    const steps: Step[] = STEPS.map((d, i) => ({ html: d.html, active: i === this.step }));
    this.steps.render(steps);

    this.room?.reseed(this.step);
    this.room?.highlight(this.hovered);
  }
}

/** One <p> per string, appended to `parent`: a D3 join like any other. */
function paragraphs(parent: AnySelection, texts: string[]): void {
  parent
    .append("div")
    .attr("class", "article-prose")
    .selectAll("p")
    .data(texts)
    .join("p")
    .text((d) => d);
}
