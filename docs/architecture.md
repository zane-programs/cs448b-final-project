# How the web app is put together

This is the guide to the code in `src/`: what the pieces are, how to write a new one, and where to
look when something goes wrong. Everything drawn here so far is a **placeholder** (made-up
numbers, lorem ipsum); the visualization itself is not designed yet.

## The idea in one paragraph

Everything visible is drawn with D3. A 2D chart is an ordinary D3 join on SVG. A 3D mark is the
same join on *scene nodes*: small objects that look enough like DOM elements for D3 to drive them,
each owning one three.js object. `selection.attr("height", 1.2)` on a `<box>` scene node sets that
box's height in metres, and a D3 transition on it animates in the room. The scan of the room is a
Gaussian splat drawn by [Spark](https://sparkjs.dev) in the same three.js scene, so boxes and scan
hide each other correctly.

## Folders

```
src/
  main.ts          entry point: reads the URL, constructs one Page
  pages/           Page, and the pages of the site
  scenes/          Scene, and one class per 3D space
  elements/        BaseElement, Element2D, Element3D, and the things you draw
  engine/          what runs a 3D view: SceneView (the frame loop), Renderer, Navigation,
                   Overlay, Data, DebugView, Emitter
  scenegraph/      what lets D3 drive three.js: SceneNode, SceneDocument, SceneEvent,
                   ScenePointer (picking), SceneAssets (loading), Manifest (scene.json)
  styles/          the stylesheets
tests/             unit tests, same folders and file names as src/
e2e/               browser tests (Playwright)
public/scenes/     one folder per space: scene.json and its files
public/data/       the tables the data pipeline wrote
```

One class per file, and the file has the class's name. Calculations with no state of their own
(collision, projection) are plain functions in a `*-math.ts` file next to the class that uses them.
A class's types are in its own file; there is no shared types file.

Files whose names start with `Demo` (and `demo-rows.ts`) are the placeholders. They show the
pattern and are meant to be deleted.

## The four kinds of thing you write

| You write a… | by extending | It owns | It is given |
|---|---|---|---|
| chart, legend, block of text | `Element2D` | one SVG or HTML node | a parent D3 selection |
| set of 3D marks | `Element3D` | one `<group>` scene node | an anchor in the room |
| 3D space with things in it | `Scene` | elements, and their state | the loaded space |
| page | `Page` | elements, 3D views, and their state | the page's root element |

Three rules hold all of it together:

1. **An element keeps no state.** `render(data)` is a D3 join, and how a mark looks depends only on
   the datum bound to it.
2. **Data goes down, events come up.** You call `element.render(rows)`. The element tells you what
   the reader did with `element.on("hover", (id) => …)`. (`on` is `d3.dispatch` underneath, so it
   behaves like `d3.zoom().on(…)`: `"hover.legend"` adds a second, named listener.)
3. **State is plain fields on the scene or page**, and one `draw()` method there turns the state
   into rows and calls `render()` on each element. Hovering a bar does not restyle the bar: it
   changes a field, and `draw()` runs every join again.

### An element

```ts
export class DemoBars3D extends Element3D<DemoMark[], { hover: string | null; select: string }> {
  private readonly height = d3.scaleLinear([0, 100], [0, 1.2]); // value → metres

  constructor(anchor: SceneSelection) {
    super(anchor, "hover", "select"); // the events this element can announce
  }

  render(rows: DemoMark[]): void {
    const x = d3.scalePoint(rows.map((d) => d.id), [-0.36, 0.36]);
    this.root
      .selectAll<d3.BaseType, DemoMark>("box")
      .data(rows, (d) => d.id)
      .join(/* enter, update, exit: see the file */)
      .attr("color", demoColour)
      .on("pointerenter", (_event, d) => this.emit("hover", d.id))
      .transition()
      .duration(600)
      .attr("height", (d) => this.height(d.value));
  }
}
```

`DemoBarChart` is the same shape with `Element2D`, `<rect>` and pixel scales. The two generic
arguments are what `render()` takes and what each event carries; a misspelled event name does not
compile.

- `Element2D`: units are CSS pixels. By default the root is an `<svg>` with a `viewBox` of
  `width` × `height`, so you lay out in fixed numbers and the browser scales the drawing to its
  box. Pass `{ tag: "div" }` or `{ tag: "g" }` for another root.
- `Element3D`: units are metres in the parent's frame. On an anchor that frame is +Y out of the
  surface, +Z toward the diner, +X to the diner's right.
- Both have `moveTo(position)` (two numbers or three) and `remove()`.

### A scene

```ts
export class DemoRoom extends DemoScene {
  static readonly manifestUrl = "./scenes/test/scene.json"; // which space it is drawn in
}

export abstract class DemoScene extends Scene<{ hover: string | null }> {
  // State
  seed = 0;
  hovered: string | null = null;

  // Elements, each on its parent
  readonly bars = new DemoBars3D(this.anchor("warmer-1"));
  readonly chart = new DemoBarChart(this.panel("right"));

  override build(): void {
    this.bars.on("hover", (id) => this.highlight(id));
    this.chart.on("hover", (id) => this.highlight(id));
    this.draw();
  }

  highlight(id: string | null): void {
    if (id === this.hovered) return;
    this.hovered = id;
    this.draw();
    this.emit("hover", id); // a scene can announce things to the page around it
  }

  private draw(): void {
    const rows = makeDemoRows(this.seed).map((d) => ({ ...d, highlighted: d.id === this.hovered }));
    this.bars.render(rows);
    this.chart.render(rows);
  }
}
```

The engine loads the space before it constructs the scene, so field initialisers can already use:

| In a scene | gives you |
|---|---|
| `this.anchor(id)` | the scene node of an anchor in `scene.json`: the parent for an `Element3D` |
| `this.panel("top" \| "left" \| "right" \| "bottom")` | a panel laid over the 3D view: the parent for an `Element2D` |
| `this.label([x, y, z])` | an HTML `<div>` that stays over a point in the room; pass a function instead to follow something that moves |
| `this.layer()` | the layer covering the whole view, for anything you place yourself with CSS |
| `this.nav` | where the reader is (`pose`, `zone`, `focus`), `flyTo(view)`, `on("zone" \| "focus", …)` |
| `this.data` | the pipeline's tables: `await this.data.table("coverage_by_month")` |
| `this.manifest` | `scene.json` as loaded |
| `this.setCutout(id, on)` | show or hide a piece of the scan |

`build()` runs once after the constructor and may be `async` (to load a table). `tick(dt)` runs
every frame; leave it out unless something must follow the camera.

### A page

A page lays itself out with plain D3 on `this.root` in its constructor, and does what takes time in
`build()`. A 3D view is one more thing on it:

```ts
this.view = new SceneView(article.append("div").attr("class", "scrolly-view"));
…
this.room = await this.view.show(DemoRoom);   // loads the space, constructs the scene, starts drawing
this.room.on("hover", (id) => this.highlight(id));
```

`new SceneView(parent, { enterPanel: false })` leaves out the panel that names the controls and
waits for "Enter"; use it where the page itself introduces the scene.

`HallPage` is one view filling the window. `DemoArticle` is text, a chart in the text, and a view
that stays put while `ScrollSteps` scroll past it; each step changes the page's state, and the page
tells the scene what to show.

## Putting text, charts and panes where you want them

Everything laid over the 3D view is ordinary HTML or SVG, so any D3 chart, styled any way, goes in
any of these places. An `Element2D` only needs a parent selection.

| You want | Use | Shown by |
|---|---|---|
| A chart, legend or controls at an edge of the view | `this.panel("top" \| "left" \| "right" \| "bottom")`. A panel scrolls its own content when there is too much, and on a narrow view the panels stack along the bottom. | `DemoBarChart` in the right panel; the button in the top one |
| A pane that scrolls by itself | Any element whose root has a height limit and `overflow: auto`. The wheel over it scrolls it and does not walk. | `DemoRowList` (`.demo-row-list`) |
| Text or a small chart pinned to a place in the room | `this.label(point)`; give the `<div>` text, HTML or an `Element2D`. A function instead of a point follows something that moves. | the caption over the demo bars |
| Anything placed anywhere on the view: a line across the middle, a full-view message, a large map | `this.layer()`, and position what you append with CSS. It lets clicks through unless a child sets `pointer-events: auto`. | the "You are at" line (`.demo-banner`) |
| Text and charts in the page, outside any 3D view | Plain D3 on the page's `root`, and elements on any selection there. | `DemoArticle`'s paragraphs and figure |
| Text that scrolls past a view that stays put | `ScrollSteps`. A step's content is HTML, and a page can append a chart into a step. | `DemoArticle` |

The look of the panels (background, width, where they sit) is CSS in `src/styles/overlay.css`, set
through a few custom properties at the top of that file; change it there or override it in your own
stylesheet.

After a click on a button in a panel, the view hands the keyboard back to the scene, so walking
keys keep working. A text field or a menu keeps the keyboard until the reader clicks the scene.

`docs/research/05-life-after-death-features.md` lists every feature of The Pudding's "Life after
death?" and says, for each, whether this framework covers it, and how.

## Scene nodes: tags and attributes

Inside an `Element3D`, `selectAll`, `data`, `join`, `append`, `attr`, `on`, `transition`, `remove`,
`classed`, `each`, `filter`, `sort`, `order`, `raise`, `lower` and `dispatch` work as on SVG.
`style`, `text` and `html` do not exist in 3D and throw with a message saying what to use instead.
Selectors are `tag`, `.class`, `#id` and combinations (`group#S03.anchor`).

| Tag | What it is |
|---|---|
| `group` | The only tag that may have children. Anchors, and every `Element3D` root, are groups. |
| `box` | A unit cube standing on y = 0, so `height` grows upward. |
| `cylinder` | Diameter 1, standing on y = 0. |
| `sphere` | Diameter 1, centred. |
| `plane` | A unit square in the local XY plane, centred, visible from both sides. |
| `mesh` | Empty until `.property("geometry", g)` and `.property("material", m)`: where custom shaders go. |
| `model` | `.attr("src", id)` shows a copy of the model with that id in `scene.json`. |

| Attribute | Sets | In a transition |
|---|---|---|
| `x`, `y`, `z` | position, metres, in the parent's frame | number |
| `width`, `height`, `depth` | size along x, y, z, metres | number |
| `scale` | all three sizes at once | number |
| `rx`, `ry`, `rz` | rotation, radians | number |
| `color` | any CSS colour | colour |
| `opacity` | 0 to 1 (see below) | number |
| `u-<name>` | a numeric uniform of a `mesh`'s shader material | number |
| `position`, `size`, `rotation` | three numbers at once, `[x, y, z]` | works; about 3× slower than scalars |
| `quaternion` | `[x, y, z, w]` | not for transitions |
| `visible` | shown or not | no |
| `id`, `class` | for selectors | |

Events on scene nodes: `click`, `pointerenter`, `pointerleave`, written
`.on("click", (event, d) => …)` exactly as on SVG. `event.point` is where the pointer hit, in
world metres.

Every node is one three.js object, which is fine for dozens or a few hundred marks and not for
tens of thousands.

**Marks and the scan.** An opaque mark and the scan hide each other correctly. A mark with
`opacity` below 1 is drawn over the scan and shows through scanned surfaces in front of it, so use
it for marks in open air. The scan is not solid where it is thin (railings, chair backs), so a mark
behind such a thing may show through.

## One frame

`SceneView.frame()` in `src/engine/SceneView.ts` is the whole loop, each step one named call:

1. `nav.update(dt)`: keys, drags and touches become a new pose, checked against the floor plan.
2. `pointer.update()`: finds the scene node under the pointer and dispatches hover events.
3. `scene.tick(dt)`: the scene's own per-frame work, if it has any.
4. `d3.timerFlush()`: brings every D3 transition, 2D and 3D, up to date for this frame.
5. `renderer.render()`: draws the scan and the scene nodes.
6. `overlay.update()`: moves the labels that follow points in the room.

How a D3 chain becomes pixels: `selection.attr("height", 1.2)` → D3 calls
`node.setAttribute("height", 1.2)` → `SceneNode.setAttribute` is one `switch` →
`object.scale.y = 1.2` → the next frame draws it. There is nothing in between.

## Spaces

A space is a folder in `public/scenes/` with a `scene.json`: the splat files, models, cutouts,
**anchors** (named points with an orientation, where elements attach), named **views** for the
camera, and the floor plan the reader can walk. `src/scenegraph/Manifest.ts` has the type and
checks the file when it loads; `just validate-scene <file>` runs the same check from the terminal.

The world is in metres, +Y up, the floor at y = 0.

## Trying it and debugging it

| Address (after `just dev`) | Shows |
|---|---|
| `/?scene=test` | the demo scene in a synthetic room |
| `/?scene=dev` | the demo scene in a real splat (after `just assets-pull`) |
| `/?page=article` | the demo article |
| add `&debug` to a scene address | anchors, floor plan, the collision mesh, a pose readout, and a pick tool that copies a clicked point as an anchor |

- A scene that fails to load says why on the page (and `scene.json` errors name the field).
- An exception inside a frame costs that frame and appears in the console; the view keeps drawing.
- `just check` runs the linter, the type checker, the unit tests and a production build;
  `just e2e` runs the browser tests.

## Where the reasons are

Why Spark, how the scan and meshes composite, exactly what D3 needs from a scene node, and the
measurements behind the limits above are recorded in `agents/web-app-spec.md`, which source
comments cite by section number. `docs/research/` holds the research reports the project started
from.
