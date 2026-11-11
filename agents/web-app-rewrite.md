# Web app rewrite: classes, folders, and a smaller authoring surface

> **Superseded on 2026-11-10 by `d3-scene.md`.** Zane reviewed the build this file describes and
> asked for one unified scene (no page or article layer), a library split from the project, and a
> surface much closer to D3 (no `Element2D` / `Element3D`; selections and `selection.call()`
> components instead). Nothing below describes the code any more. It is kept for the reasoning.

Status: **approved by Zane on 2026-11-10 ("that's just what I had in mind") and built the same
day.** §1 to §12 below are the spec as approved. "As built" lists where the code ended up
different, and wins where the two disagree. The guide for people is `docs/architecture.md`.

## As built: differences from the approved draft

- **`Page` is smaller than §5.4.** It has `root` and `build()` and nothing else. A page makes a
  view with `new SceneView(parent)`; there is no `sceneView()` helper and no `dispose()`. A missing
  WebGL 2 is handled by `SceneView.show()`, which puts the message in the view and rejects.
- **A page lays itself out in its constructor**, with plain D3 on `this.root`, and `build()` is
  for what takes time. The same two steps as a `Scene`, so every field is set by the constructor.
- **`SceneView` has an `enterPanel` option** (default true). The article turns it off, so the hall
  is visible while the steps scroll; a click on the scene still focuses it.
- **`Scene.label(at)`** returns a D3 selection of a `<div>` that follows a point in the room.
- **`overlay.panel()` and `overlay.label()` return D3 selections**, and `SceneAssets.load()` is
  handed the `Renderer` (it used to search the three.js scene for Spark's renderer).
- **The demo scene is `DemoScene`** (abstract) with `DemoRoom` and `DemoFireplace` naming the
  space. Its rows carry `highlighted` and `selected`. `Arrillaga` exists and is empty on purpose.
- **An unknown `?scene=` name** is reported on the page by `main.ts`.
- **§10 changed** after the owner asked for `agents/`: the first spec's research record is
  `agents/web-app-spec.md`, not a file in `docs/research/`.
- **Tests:** the test of the old worked example and the state tests are gone with what they
  tested; `tests/elements/Element3D.test.ts` and `e2e/article.spec.ts` are new.

## 1. Why

The first message of this project asked for a "custom, object-oriented (modern JS `class`es, that
is) abstraction over the DOM", with D3 driving both the page and the three.js scene. What was built
keeps the D3 part and misses the rest:

- `src/` has three classes, all in `scene-dom.ts`. Everything else is a `createX()` function
  returning a closure, with its shape declared separately in a 328-line `types.ts`.
- 17 source files and 12 test files sit flat in `src/`.
- To draw five bars, the author writes a function that takes a seven-member `ctx`, returns
  `{ update(state, prev) }`, compares state fields by hand, and builds a 3D and a 2D chart in one
  closure. The shared state already has fields (`plate`, `mode`, `filters`) for designs nobody made.

What stays: the layer that lets real D3 selections drive three.js objects (`SceneNode`), and the
verified behaviour of the engine (splat loading, compositing, navigation and collision, picking,
the debug view). They get a new shape, not new logic.

## 2. Decisions (Zane's answers, 2026-11-10)

| Question | Decision |
|---|---|
| Building block | One base class, with `Element2D` and `Element3D` between it and what you write |
| Names | `BaseElement`, `Element2D`, `Element3D` (a class called `Element` would hide the browser's type) |
| "Scene" | One 3D space: `class Arrillaga extends Scene` |
| Keeping things in sync | Events, connected in the scene (or page) class, as D3-idiomatic as possible |
| Reactivity | State arrives as joined data: elements keep no state; the composer folds state into rows and re-runs the joins |
| Page | A `Page` class now, with a concrete lorem-ipsum article demo, not a stub |
| Folders | By role, one level deep |
| Tests | `tests/` mirroring `src/` |
| Demos | Both demos are written as the real thing would be: plain D3 joins in 2D and in 3D, placeholder content only |

## 3. Rules

1. **Things with a lifetime are classes**, one per file, the file named after the class. Pure
   calculations stay functions, in a `*-math.ts` file beside the class that uses them.
2. **An element owns one node.** It is given a parent D3 selection, appends its `root` there, and
   draws only inside it.
3. **Data goes down, events come up.** You call `render(data)` on an element; it tells you what the
   reader did through `.on("hover", …)`.
4. **Elements keep no state.** What a mark looks like depends only on the datum bound to it.
5. **State is plain fields on whoever composes** (a `Scene` or a `Page`), and one `draw()` method
   there turns state into data and calls `render()`.
6. **A superclass exists only when two real subclasses share code.**
7. **Types live beside their class.** There is no shared types file.

## 4. Folders

```
src/
  main.ts          entry point: reads the URL, constructs one Page
  engine/          what runs a 3D view; you rarely open it
                   Emitter, SceneView, Renderer, Navigation (+ navigation-math), Overlay,
                   Data (+ generated data-types), DebugView (+ debug-math), reduced-motion
  scenegraph/      the layer that lets D3 drive three.js
                   SceneNode, SceneDocument, SceneEvent, ScenePointer, SceneAssets, Manifest
  elements/        BaseElement, Element2D, Element3D, ScrollSteps  + the elements you write
  scenes/          Scene                                           + the scenes you write
  pages/           Page, HallPage                                  + the pages you write
  styles/          base.css, overlay.css, article.css
tests/             unit tests, same folders and names as src/
e2e/               browser tests
```

`pages/` is a fifth folder, added because you asked for a `Page` class after choosing four.
The demo classes (§7) sit in `elements/`, `scenes/` and `pages/` with a `Demo` prefix, so they show
where yours go and are easy to delete.

## 5. The classes you write against

The code in §5.1, §5.2 and §6 was type-checked against the project in a throwaway prototype
(TypeScript 7, d3 7.9, the existing `SceneNode`), and a 3D element was run against the real scene
graph. §5.3 to §5.5 give signatures, not finished code.

### 5.1 `Emitter` (engine/)

```ts
/**
 * Something that announces events. This is d3.dispatch with a class around it, so `.on()` works
 * as it does on d3.zoom() or d3.brush(): "hover" sets the listener, "hover.legend" adds a second
 * one under its own name, and a null listener removes it.
 *
 * `Events` maps each event name to the one value its listeners receive.
 */
export class Emitter<Events extends Record<string, unknown>> {
  private readonly dispatcher: Dispatch<object>;

  constructor(...names: (keyof Events & string)[]) {
    this.dispatcher = dispatch(...names);
  }

  on<Name extends keyof Events & string>(
    name: Name | `${Name}.${string}`,
    listener: ((value: Events[Name]) => void) | null,
  ): this {
    this.dispatcher.on(name as string, listener);
    return this;
  }

  protected emit<Name extends keyof Events & string>(name: Name, value: Events[Name]): void {
    this.dispatcher.call(name, this, value);
  }
}
```

Elements, scenes and `Navigation` extend it. A misspelled event name is a compile error.

### 5.2 `BaseElement`, `Element2D`, `Element3D` (elements/)

```ts
/** Any d3 selection: of HTML or SVG elements, or of scene nodes. */
export type AnySelection = d3.Selection<any, any, any, any>;

/**
 * One visual thing on the page or in the 3D scene.
 *
 * An element owns exactly one node, `root`, appended to the parent it is given; everything it
 * draws goes inside. It keeps no state: render(data) is a D3 join, and what the marks look like
 * depends only on the data bound to them. What the reader does to it comes back out as events.
 */
export abstract class BaseElement<Data, Events extends Record<string, unknown> = Record<never, never>>
  extends Emitter<Events>
{
  readonly root: d3.Selection<d3.BaseType, unknown, null, undefined>;

  constructor(parent: AnySelection, tag: string, ...eventNames: (keyof Events & string)[]) {
    super(...eventNames);
    this.root = parent.append(tag);
  }

  /** Draw `data`. Called again whenever the data changes; the join works out what changed. */
  abstract render(data: Data): void;

  remove(): void {
    this.root.remove();
  }
}
```

```ts
/**
 * An element drawn with HTML or SVG: a chart, a legend, a block of text. Units are CSS pixels.
 * By default the root is an <svg> whose viewBox is width × height, so the drawing scales with
 * whatever box the page gives it and subclasses can lay out in fixed numbers.
 */
export abstract class Element2D<Data, Events …> extends BaseElement<Data, Events> {
  readonly width: number;
  readonly height: number;

  constructor(parent: AnySelection,
              options: { tag?: string; width?: number; height?: number } = {},
              ...eventNames: (keyof Events & string)[]) { … }

  /** Move the element within its parent, in pixels. */
  moveTo([x, y]: Vec2): this { … }
}

/**
 * An element drawn in the 3D scene, out of scene nodes (<group>, <box>, <cylinder>, <model>, …).
 * Units are metres, in the frame of the parent it was given. On an anchor, local +Y points out of
 * the surface, +Z toward the diner and +X to the diner's right.
 */
export abstract class Element3D<Data, Events …> extends BaseElement<Data, Events> {
  constructor(parent: SceneSelection, ...eventNames: (keyof Events & string)[]) {
    super(parent, "group", ...eventNames);
  }

  /** Move the element within its parent, in metres. */
  moveTo(position: Vec3): this { … }
}
```

That is all the two subclasses hold to begin with: the root tag, the units, and a position of the
right dimension. Margins, axes, per-frame hooks and the like are added when two elements need them.

### 5.3 `Scene` (scenes/)

A scene is one 3D space. The engine loads the space, then constructs your scene in it.

```ts
export abstract class Scene<Events extends Record<string, unknown> = Record<never, never>>
  extends Emitter<Events>
{
  // Each subclass also declares which scene.json it is drawn in:
  //   static readonly manifestUrl = "./scenes/test/scene.json";

  /** The scene node of an anchor in scene.json: the parent to give an Element3D. */
  anchor(id: string): SceneSelection;
  /** One of the four panels laid over the 3D view: the parent to give an Element2D. */
  panel(slot: "top" | "left" | "right" | "bottom"): HtmlSelection;
  /** An HTML <div> that follows a point in the room: the parent for a label. */
  label(at: Vec3): HtmlSelection;

  readonly nav: Navigation;     // pose, flyTo(view), .on("zone" | "focus", …)
  readonly data: Data;          // data.table("…"), data.catalog()
  readonly manifest: SceneManifest;
  /** Show or hide one of the scan's cutouts (a box or sphere of splats removed). */
  setCutout(id: string, enabled: boolean): void;

  /** Called once, after the constructor: load data, then draw for the first time. */
  build(): void | Promise<void> {}
  /** Called every frame. Only for things that must follow the camera. */
  tick(dtSeconds: number): void {}
}
```

### 5.4 `Page` (pages/)

A page owns the document. Its `build()` is ordinary D3 on `this.root`; the 3D view is one thing
among the others on it.

```ts
export abstract class Page {
  /** d3.select(the element the page fills), usually document.body. */
  readonly root: HtmlSelection;

  constructor(root: HTMLElement);

  /** Append the page's content and connect it. */
  abstract build(): void | Promise<void>;

  /** A 3D view in `parent`, or a plain message there if the browser has no WebGL 2. */
  protected sceneView(parent: AnySelection, options?: SceneViewOptions): SceneView;

  /** Stops every 3D view the page made. */
  dispose(): void;
}
```

### 5.5 `SceneView` (engine/)

What `mount()` is today: the canvas, the renderer, the overlay, the loading and "enter" panels,
and the frame loop, for one container.

```ts
const view = new SceneView(parent, { autofocus: true, debug: false });
const room = await view.show(DemoRoom);   // loads DemoRoom.manifestUrl, constructs it, builds it
view.dispose();
```

The frame, in order, each step one named call:

```ts
this.nav.update(dt);          // input → pose → camera; announces zone and focus
this.pointer.update();        // picking; pointerenter / pointerleave on scene nodes
this.scene.tick(dt);          // the scene's own per-frame work, if it has any
d3.timerFlush();              // every transition, 2D and 3D, current for this frame
this.renderer.render();
this.overlay.update();        // move the labels that follow points in the room
```

## 6. Worked example (placeholder data; not a design)

A 3D element and a 2D element, drawn from the same rows:

```ts
type BarEvents = { hover: string | null };
const colour = d3.scaleOrdinal<string, string>(d3.schemeTableau10);
const fill = (d: Row) => (d.highlighted ? "white" : colour(d.group));

export class DemoBars3D extends Element3D<Row[], BarEvents> {
  private readonly height = d3.scaleLinear([0, 100], [0, 1.2]); // value → metres

  constructor(anchor: SceneSelection) {
    super(anchor, "hover");
  }

  render(rows: Row[]): void {
    const x = d3.scalePoint(rows.map((d) => d.id), [-0.36, 0.36]);
    this.root
      .selectAll<d3.BaseType, Row>("box")
      .data(rows, (d) => d.id)
      .join((enter) =>
        enter.append("box").attr("width", 0.12).attr("depth", 0.12).attr("height", 0))
      .attr("x", (d) => x(d.id) ?? 0)
      .attr("color", fill)
      .on("pointerenter", (_event, d) => this.emit("hover", d.id))
      .on("pointerleave", () => this.emit("hover", null))
      .transition()
      .duration(600)
      .attr("height", (d) => this.height(d.value));
  }
}

export class DemoBarChart extends Element2D<Row[], BarEvents> {
  constructor(parent: AnySelection) {
    super(parent, { width: 240, height: 160 }, "hover");
  }

  render(rows: Row[]): void {
    const x = d3.scaleBand(rows.map((d) => d.id), [0, this.width]).padding(0.2);
    const y = d3.scaleLinear([0, 100], [this.height, 0]);
    this.root
      .selectAll<SVGRectElement, Row>("rect")
      .data(rows, (d) => d.id)
      .join("rect")
      .attr("x", (d) => x(d.id) ?? 0)
      .attr("width", x.bandwidth())
      .attr("fill", fill)
      .on("pointerenter", (_event, d) => this.emit("hover", d.id))
      .on("pointerleave", () => this.emit("hover", null))
      .transition()
      .duration(600)
      .attr("y", (d) => y(d.value))
      .attr("height", (d) => this.height - y(d.value));
  }
}
```

The scene that composes them. State is fields; `draw()` is the only place anything is drawn:

```ts
export class DemoRoom extends Scene<{ hover: string | null }> {
  static readonly manifestUrl = "./scenes/test/scene.json";

  // State
  rows: Row[] = [];
  hovered: string | null = null;

  // Elements, each on its parent
  readonly bars = new DemoBars3D(this.anchor("warmer-1"));
  readonly chart = new DemoBarChart(this.panel("right"));

  constructor(stage: Stage) {
    super(stage, "hover");
    this.bars.on("hover", (id) => this.highlight(id));
    this.chart.on("hover", (id) => this.highlight(id));
  }

  override build(): void {
    this.rows = makePlaceholderRows(0);
    this.draw();
  }

  highlight(id: string | null): void {
    this.hovered = id;
    this.draw();
    this.emit("hover", id);
  }

  /** State → data → joins. */
  private draw(): void {
    const rows = this.rows.map((d) => ({ ...d, highlighted: d.id === this.hovered }));
    this.bars.render(rows);
    this.chart.render(rows);
  }
}
```

And the entry point:

```ts
// main.ts
const page = params.get("page") === "article"
  ? new DemoArticle(document.body)
  : new HallPage(document.body, SCENES[params.get("scene") ?? "test"]);
await page.build();
```

To write a new chart you need: `Element2D` or `Element3D`, `this.root`, `render(data)`,
`this.emit(…)`. To place it: `scene.anchor(id)`, `scene.panel(slot)`, or any D3 selection.

## 7. The demos

Both are placeholders with lorem ipsum text and random numbers from a seed. They exist to show the
medium working and to be the pattern for the real code, so they are written to the same standard:
plain D3 joins, 2D and 3D, no shortcuts around the classes above.

**A. Standalone hall** (`/?scene=test`, `/?scene=dev`, each also with `&debug`)

- `HallPage` fills the viewport with one `SceneView`.
- `DemoRoom` (the synthetic test room, which the browser tests use) and `DemoFireplace` (Spark's
  public fireplace splat) share one class body and differ only in `manifestUrl`. The fireplace
  scene gets one anchor in its `scene.json`, picked with the debug view, so 3D bars stand in a real
  splat.
- Shows: 3D bars and a 2D chart from the same rows; hover linked both ways; click to select; a
  label that follows a point in the room; a button that draws new numbers, so the join's enter,
  update and exit transitions run.

**B. Article** (`/?page=article`)

- `DemoArticle extends Page`: a heading and lorem paragraphs (a D3 join over an array of strings),
  a figure holding a `DemoBarChart` in ordinary page flow, then a section where a `SceneView`
  stays fixed while three lorem "steps" scroll past it, then closing text.
- `ScrollSteps` is an `Element2D`: it joins one `<div>` per step and announces `"step"` when one
  scrolls into view. It is the one non-demo element this rewrite adds.
- Shows: scroll position → page state → `room.reseed(step)` and `room.nav.flyTo(view)`; hover in
  the article's chart highlights the 3D bar and the reverse (the scene's `"hover"` event coming up
  to the page). The test scene gains two more named views for the camera to fly between.

## 8. Engine: what each file becomes

| Today | Becomes | What changes besides the shape |
|---|---|---|
| `app.ts` `mount()` | `engine/SceneView.ts` | Takes a `Scene` class instead of exhibit functions |
| `renderer.ts` | `engine/Renderer.ts` | — |
| `nav.ts`, `nav-math.ts` | `engine/Navigation.ts`, `navigation-math.ts` | Announces `"zone"` and `"focus"` instead of writing shared state |
| `overlay.ts` | `engine/Overlay.ts` | `panel()` and `label()` return D3 selections |
| `data.ts`, `data-types.ts` | `engine/Data.ts`, `data-types.ts` | The pipeline's export writes the generated file to the new path |
| `debug.ts`, `debug-math.ts` | `engine/DebugView.ts`, `debug-math.ts` | — |
| `reduced-motion.ts` | `engine/reduced-motion.ts` | Stays a function |
| `scene-dom.ts` | `scenegraph/SceneNode.ts`, `SceneDocument.ts`, `SceneEvent.ts` | Split by class; no logic change |
| `scene-events.ts` | `scenegraph/ScenePointer.ts` | — |
| `scene-loader.ts` | `scenegraph/SceneAssets.ts` | `SceneAssets.load(url)` returns an object holding the splats, models, proxy and cutouts |
| `manifest.ts` | `scenegraph/Manifest.ts` | Holds the `scene.json` types as well |
| `exhibits/placeholder.ts` | `DemoBars3D`, `DemoBarChart`, `DemoRoom` | §6 |
| `state.ts`, `types.ts` | deleted | State is fields on scenes and pages; types sit beside their classes |

Deleted concepts: `Exhibit`, `ExhibitFactory`, `ExhibitContext`, `AppState`, `MarkRef`,
`update(state, prev)`, and the state fields `plate`, `mode` and `filters`.

## 9. Tests

- Unit tests move to `tests/`, in the same folders and under the same names as `src/`.
- The existing tests for the scene graph, picking, navigation, the manifest, the overlay, data and
  the debug maths carry over with their imports changed. `state.test.ts` goes with `state.ts`.
- New: `BaseElement` / `Element3D` (root, events, remove) and `DemoRoom` (a hover on either element
  re-renders both with the row highlighted), both on the real scene graph in Node.
- 2D elements need a browser DOM, so they are covered by the Playwright tests rather than by a new
  DOM-emulation dependency. `e2e/` gains one test for the article page.
- Same standard as before: nothing timing- or load-dependent, nothing that restates the code.

## 10. Documents

- This file replaces `docs/architecture.md` (1,430 lines), with a reference table of the scene
  tags and attributes added, since the author needs it.
- The old document's research record (why Spark, how splats and meshes composite, what D3 needs
  from a node, the measurements) moves to `docs/research/05-engine-decisions.md`, trimmed of the
  sections this rewrite replaces.
- The README's command table, "Try it" and to-do sections are updated for the new URLs.

## 11. Build order

1. `Emitter`, `BaseElement`, `Element2D`, `Element3D`, `Scene`, `Page`, with their tests.
2. `SceneView` and the engine classes; `state.ts` and `types.ts` deleted; `scenegraph/` split.
3. Demo A, then demo B.
4. Tests moved and extended; browser tests updated; `just check` and `just e2e` green.
5. Documents.

The lead writes steps 1, 2's `SceneView`, and both demos. The mechanical conversions in step 2
(closure → class, no logic change) may go to one builder with a before-and-after example, reviewed
against Zane's messages as well as this file.

## 12. Calls I made that you should confirm or overrule

1. **A scene is handed over as a class, not an instance:** `view.show(DemoRoom)`, with
   `static manifestUrl`, where the preview you picked had `show(new TestRoom())`. Reason: the
   engine can load the space first and construct the scene inside it, so elements can be plain
   field initialisers (`readonly bars = new DemoBars3D(this.anchor("warmer-1"))`) and no field is
   ever half-initialised.
2. **Scenes announce events too** (`room.on("hover", …)`), so a page can link its own charts to
   what happens in the hall. Rule 3 then holds at every level.
3. **A hover re-runs the join**, as you chose. One visible consequence: a height transition that is
   still running when you hover starts over from where it is.
4. **2D charts size by SVG `viewBox`** (drawn at a fixed logical size, scaled by CSS). No resize
   code. An element that needs its real pixel size can still measure its root.
5. **`Scene` shares its name with three.js's `Scene`.** Two engine files import both and rename
   three's on import. If that bothers you, the alternative name is `Space`.
6. **No DOM-emulation dependency for unit tests** (§9).
7. **The 1,430-line architecture document is retired** to a shorter research record (§10).
