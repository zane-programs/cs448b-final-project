# How the web code is put together

This is the guide to the code in `lib/` and `src/`: what the pieces are, how to write a scene, and
where to look when something goes wrong. Everything drawn so far is a **placeholder** (made-up
numbers, lorem ipsum); the visualization itself is not designed yet.

`lib/README.md` is the reference: every name the library exports, every 3D tag and attribute.

## The idea in one paragraph

The whole experience is one scene that fills the window: a walkable 3D scan with data drawn in it
and over it. Everything visible is drawn with D3. A 2D chart is an ordinary D3 join on SVG. A 3D
mark is the same join on *3D nodes*: small objects that look enough like DOM elements for D3 to
drive them, each owning one three.js object. `selection.attr("height", 1.2)` on a `<box>` sets
that box's height in metres, and a D3 transition on it animates in the room. The scan is a
Gaussian splat drawn by [Spark](https://sparkjs.dev) in the same three.js scene, so boxes and scan
hide each other correctly.

## Library and project

```
lib/        d3-scene: the library. D3, extended to a 3D scene. Knows nothing about dining halls.
src/        the project: the Arrillaga scene, loading the data tables, the project's styles.
tests/      unit tests: tests/lib/ mirrors lib/, tests/src/ mirrors src/
e2e/        browser tests (Playwright, on the real GPU)
public/     scene files (scenes/) and the data tables the pipeline wrote (data/)
```

The project imports the library by name, as it would an installed package:

```ts
import * as d3 from "d3";
import { mount, Scene } from "d3-scene";
```

`lib/index.ts` is everything the library exports. A lint rule fails any import from `lib/` into
`src/`, so the library cannot come to depend on the project.

Inside `lib/`:

```
Scene.ts, mount.ts   what a project extends and calls
world/               3D nodes for D3: SceneNode, the tags (tags/), pointer events
walk/                walking: input, movement, zones, guided camera moves
a11y/                keyboards, screen readers, the start screen, the reader's choices
markdown/            Markdown explainers: the build step and the component
render/              the renderer, loading a space, scene.json
debug/               the ?debug view
examples/            the placeholder scene: the worked example, and what the tests look at
styles/scene.css     the library's stylesheet
```

Files whose names start with `Demo` or `demo` are the placeholders. They show the pattern and are
not part of the project.

## Writing a scene

A scene is one class. It holds the state as plain fields and draws it with ordinary D3.

```ts
import * as d3 from "d3";
import { Scene } from "d3-scene";

export class Hall extends Scene {
  static readonly manifestUrl = "./scenes/arrillaga/scene.json";   // the space it is drawn in
  static readonly title = "Arrillaga Family Dining Commons";

  // ---- State: plain fields
  hovered: string | null = null;

  // ---- Once: the structure that never changes, and the wiring
  override build(): void {
    this.overlay.append("aside").attr("class", "d3s-panel d3s-right").append("svg");
    this.walk.on("zone", (id) => this.arrive(id));
    this.draw();
  }

  // ---- What changes the state ends in draw()
  highlight(id: string | null): void {
    this.hovered = id;
    this.draw();
  }

  // ---- State → rows → joins: the only place anything is drawn
  private draw(): void {
    const rows = …;
    this.world.select("#warmer-1").selectAll("box")
        .data(rows, (d) => d.id)
        .join("box")
        .attr("fill", (d) => (d.id === this.hovered ? "white" : colour(d)))
        .attr("aria-label", (d) => `${d.name}: ${d.value}`)
        .on("pointerenter focus", (event, d) => this.highlight(d.id))
      .transition().duration(600)
        .attr("height", (d) => metres(d.value));

    this.overlay.select("svg").datum(rows).call(this.chart);
  }
}
```

and `src/main.ts` starts it: `mount(Hall, "#app")`.

Three rules hold it together:

1. **State is plain fields on the scene.** Methods change a field and call `draw()`.
2. **`draw()` is the only place anything is drawn.** It turns the state into rows and joins the
   rows to every drawing. Hovering a bar does not restyle the bar: it changes a field, and every
   join runs again.
3. **Everything you draw on is a D3 selection.** There is nothing else to learn:

| | What it is | You write |
|---|---|---|
| `this.world` | the 3D world. Each anchor in `scene.json` is a `<group>` in it, found by id | `this.world.select("#warmer-1").selectAll("box").data(rows).join("box")` |
| `this.overlay` | the HTML layer over the view | `this.overlay.append("svg")`, `this.overlay.select(".legend")` |
| `this.camera` | the reader's eye, as a node | `this.camera.transition().duration(800).call(this.walk.to, "counter")` |

`lib/examples/DemoScene.ts` is a complete scene that uses each of these once.

## In the 3D world

Positions are metres. Under an anchor, they are measured from the anchor's point: +X along the
counter to the reader's right, +Y up out of the surface, +Z toward the reader.

- **Marks.** `box`, `cylinder`, `sphere`, `plane` are unit shapes sized by `width`, `height`,
  `depth`. Colour is `fill`, as in SVG. `opacity`, `visible`, `position`, `rotation` and `scale`
  work on every node and all of them transition.
- **Text and lines in the world.** `<text>` and `<line>` are written as SVG's are
  (`.text(…)`, `font-size`, `text-anchor`; `x1 … z2`, `stroke`, `stroke-width`). They are part of
  the 3D picture, so the scan and other marks can hide them.
- **A model from a file.** `append("model").attr("href", "./models/tray.glb")` places any glTF or
  GLB file. `fill`, `opacity` and `shading` apply to it; it announces `load`.
- **HTML in the world.** `append("html")` is a 3D node (it joins, has a position in metres, moves
  with its parent) whose content is ordinary HTML and SVG: carry on with `.append("svg")`. The
  browser draws it with CSS 3D transforms, so it can stand at any angle; it is always in front of
  the scan. `.attr("size", "screen")` keeps it facing the reader at the size its CSS says.
- **A tag of your own.** `tag("tray", { create, attributes })` adds a kind of mark: which
  three.js object it makes, and what its attributes do. `lib/examples/demoGauge.ts` defines one
  drawn by a custom shader; every uniform of a shader is an attribute named `u-<name>`.
- **Anything else.** `<mesh>` takes any three.js geometry and material through `.property(…)`,
  and `.attr("matrix", m.elements)` sets a whole transform (a shear, a mirror).

## Over the view

`this.overlay` is one HTML element covering the view. Append anything to it.

- Give a child the classes `d3s-panel d3s-left` (or `-right`, `-top`, `-bottom`) to dock it at an
  edge. On a narrow screen the panels stack along the bottom.
- Add `d3s-scroll` to a pane that scrolls itself. The wheel over it scrolls it and does not walk.
- Anything else is placed by your own CSS (`position: absolute`).

The look of the panels is a few custom properties at the top of `lib/styles/scene.css`.

## Reusable pieces are `selection.call()` components

A chart you want to use twice is written the way D3's own components are (`d3.axisLeft`,
`d3.brush`): a factory returns a function for `selection.call()`, configured by chained methods,
and what the reader does comes back through `.on()`.

```ts
const chart = demoBarChart().width(240).on("hover", (id) => this.highlight(id));
this.overlay.select("svg").datum(rows).call(chart);     // call it again when rows change
```

`lib/examples/demoBarChart.ts` (SVG) and `demoRowList.ts` (HTML) are the patterns. A component
keeps no data: everything it draws comes from what is bound to the selection.

## Walking, and following the walk

The scene fills the window and the page never scrolls, so input goes to the walk:

- Arrow keys walk and turn, wherever the keyboard focus is. W A S D work while the 3D view itself
  has the focus (a click on the scene gives it).
- The wheel walks, except over a pane that scrolls itself. Drag looks around. On a touch screen,
  drag up and down to walk and sideways to turn.

`this.walk` is a behaviour shaped like `d3.zoom()`:

```ts
this.walk.on("zone", (id) => …);      // the reader walked into an anchor's trigger circle
this.walk.on("facing", (id) => …);    // which anchor the reader is looking at
this.walk.on("move", (pose) => …);    // every change of position or direction
this.walk.pose();                     // { x, z, yaw, pitch }
this.walk.sees([x, y, z]);            // is this point in view?
```

A guided camera move is a D3 transition on the camera node, so its duration, easing and `"end"`
are D3's: `this.camera.transition().duration(800).call(this.walk.to, "counter")`, where
`"counter"` is a view named in `scene.json`. Any walking input stops it.

"move" fires on every step. To make a drawing depend on where the reader is, put the pose through
a scale and redraw when the answer changes; `DemoScene.stand()` does this with
`d3.scaleThreshold`.

Anything that must run every frame is a `d3.timer`; the library's frame loop flushes D3's timers.

## Markdown explainers

Text for the reader can be written in a Markdown file and imported:

````md
## Lorem ipsum

There are **{{count}}** rows. Walk to [the counter](#counter).

```d3 A caption for the figure
import { demoDots } from "./demo-blocks"
```

---

## A second section
````

```ts
import makeExplainer from "./demo-explainer.md";

const explainer = makeExplainer().on("linkclick", (href) => this.goTo(href.slice(1)));

this.overlay.select(".explainer")
    .datum({ count: rows.length })               // fills {{count}}
    .call(explainer.section(this.step), this);   // `this` is handed on to every block
```

- A `d3` fence holds an import. The function it names is a **D3 block**: an ordinary component,
  called on a `<figure>` where the fence was. A wrong path or name fails the build.
- `{{name}}` is filled from the datum; a line of `---` splits sections; a link to `#something`
  is reported to the scene (`linkenter`, `linkleave`, `linkclick`), which decides what it means.
- The Markdown is turned into HTML when the site is built, so no Markdown parser is sent to the
  browser.
- `just vscode-install` adds completion, error underlines and go-to-definition for `d3` fences to
  VS Code (`tools/vscode-d3-scene/`).

## Accessibility

The library does the parts that a canvas would otherwise lose; `docs/accessibility.md` has the
whole account and the checklist. In short:

- Give a 3D mark an `aria-label` in the join, as you would an SVG mark. The library keeps an
  invisible twin of it on the page, so Tab reaches the mark, Enter clicks it, and a screen reader
  names it. Listen for `"pointerenter focus"` and both a mouse and a keyboard highlight it.
- Every scene opens behind a start screen where the reader can choose less motion, more contrast,
  and on-screen move buttons. `this.prefers` tells your own drawing what was chosen.
- `this.announce("…")` says something to a screen reader that a sighted reader would just see.

## One frame

`SceneView.frame()` in `lib/SceneView.ts` is the whole loop, each step one named call:

1. apply a change of size
2. `d3.timerFlush()`: every D3 transition and timer, 2D and 3D, is brought up to date
3. the walk: input → pose → camera; then "move", "zone" and "facing" are announced
4. picking: which 3D node is under the pointer; `pointerenter` / `pointerleave`
5. nodes that face the camera are turned to it
6. draw the 3D picture, then the HTML that is placed in it
7. move each mark's twin to where the mark was drawn

## Spaces: `scene.json`

A space is a folder in `public/scenes/` with a `scene.json`: which splat files to draw, the
anchors (named places with a position and a facing), the views (named camera poses), and the floor
plan the reader can walk. `lib/render/Manifest.ts` has the type and the validation;
`just validate-scene PATH` checks a file. The capture pipeline in `tools/capture/` writes one from
a scan.

## Trying it and debugging

`just dev`, then:

- `/?scene=test`: the placeholder scene in a small synthetic room.
- `/?scene=test&debug`: the same with the debug view. It draws every anchor's axes and id, the
  floor plan and the collision proxy, shows the pose, the frame time and a count of flashes, and
  a click on a surface copies that point as an anchor for `scene.json`.
- `/?scene=dev`, after `just assets-pull`: the same scene standing in a real Gaussian splat.

When something is wrong:

| Symptom | Look at |
|---|---|
| A 3D mark is not where expected | `?debug`: the anchor's axes show its frame. Positions are metres from the anchor. |
| "unknown scene attribute" | The attribute tables in `lib/README.md`; a tag's own attributes are in its file in `lib/world/tags/`. |
| A transition does nothing | Its start value comes from `getAttribute`; check the node has the attribute before the transition starts. |
| Keys do not walk | Arrows are left to a focused text field, select or scrolling pane; letters need the focus on the 3D view. |
| A mark cannot be reached with Tab | It needs an `aria-label` or a `click` listener (`lib/a11y/twin-tree.ts`). |
| The scene will not load | The message on the page names the file; `just validate-scene` checks `scene.json`. |

`just check` runs the linter, the type checker, the unit tests and a production build.
`just e2e` runs the browser tests.
