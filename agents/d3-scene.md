# d3-scene: one unified scene, as a library that extends D3

**Status: approved by Zane on 2026-11-10 ("That sounds good"), with §5.5 added at his request,
and built on 2026-11-10 and 11.** It replaces `web-app-rewrite.md` as the current word on how web
code is shaped. §14 lists where the build differs from the text below; where they disagree, §14
and the code are right.

Sections are numbered so that source comments can cite them; do not renumber.

## 1. Why this exists

On 2026-11-10 Zane reviewed the class-based rewrite and asked for four changes.

1. **One scene, not a page with a scene in it.** "Life after death?" is one full-window
   experience, and its page never scrolls. The article demo (a scroll column over a pinned 3D
   view) was a wrong reading: it gave two modes of control, and the wheel was ambiguous between
   scrolling the page and walking.
2. **A library, separate from the project.** "Treat the D3 scene, article, and page layers as a
   library", and organise the repo that way.
3. **Much closer to D3.** "Think of it as an extension to D3 that you can use within a sandbox."
   D3 as taught in class should be what composing a scene looks like, not only the inside of an
   element.
4. **Markdown explainers with D3 blocks**, as a kind of overlay that interacts with the 3D scene.

Then, during the questions: **accessibility is a first-class concern of the library layer**
(WCAG 2.2 AA), so that someone writing ordinary D3 with this library gets a visualization that is
not hostile to people using screen readers, with low vision, with photosensitivity, or who ask
their browser for reduced motion.

The standing rules are unchanged: Zane designs the visualization (everything drawn here is a
labelled placeholder), readable beats clever, tests that mean something, git stays local.

## 2. What Zane decided (2026-11-10)

| Question | Answer |
|---|---|
| Shape of code written with the library | One `Scene` class per space holds state; everything inside it is a D3 selection; reusable pieces are functions for `selection.call()`. `Element2D` / `Element3D` go away. |
| What "sandbox" means | The scene itself: one full-window space the library sets up, inside which you write D3 freely. |
| Who gets the wheel and keys | Always the walk. Exceptions: the wheel over a pane that scrolls itself; typing in a field. No click-to-enter mode. |
| The page layer | Removed: `Page`, `HallPage`, `DemoArticle`, `ScrollSteps`. The lorem-ipsum demo is rebuilt inside the scene. |
| D3 blocks in Markdown | The code fence holds a real `import` of an exported TypeScript function, resolved at build time. |
| Other text ↔ 3D bridges | Links announce events; `{{values}}` from the bound datum; sections shown one at a time. |
| VS Code plugin | Completion of paths and exported names in a `d3` fence, errors for a missing file or export, go-to-definition, highlighting. |
| Repo | `lib/` (library), `src/` (project), `tools/` (capture, pipeline, collector, EDA, scripts), `data/` (annotations, collected, build). README is a friendly skeleton for people. |
| Library name | `d3-scene`. |
| Accessibility target | WCAG 2.2 AA, built into the library layer only. |
| Accessibility delivery | Opt-in on the library's start screen (see §9.1 for the conditions that make this work). |
| Walking keys | Arrows always; W A S D only while the 3D view has focus (WCAG 2.1.4). |
| 2D things placed in 3D | HTML positioned with CSS 3D transforms so it shares the 3D space, including rotation. Always drawn in front of the scan; accepted. |
| 3D extension points now | Define your own tags; 3D `text` and `line` tags; one shader-backed placeholder mark. |
| Low vision and photosensitivity | Follow contrast settings; a calmer scan on request; a flash warning in the debug view. |
| Colour names on 3D marks | `fill` and `stroke`, as in SVG. |
| Moving the camera | Like `d3.zoom`: `walk` is a behaviour, the camera is a node, guided moves are D3 transitions. |

Still deferred from earlier: an overhead camera, a second live view, animated crowds.

## 3. Repository layout

```
lib/        d3-scene, the library. Imports d3, three and Spark. Never imports from src/.
src/        the project: the Arrillaga scene, loading the pipeline's tables, the project's styles.
tools/      everything that is not the web app: capture/, pipeline/, collector/, eda/, scripts/,
            vscode-d3-scene/
data/       annotations/, collected/, build/
tests/      unit tests: tests/lib/ mirrors lib/, tests/src/ mirrors src/
e2e/        browser tests
public/     scene files and the browser's data tables
docs/       for people        agents/   for coding agents
```

- One `package.json` and one `just check`. The project imports the library by name:
  `import * as d3s from "d3-scene"` (an alias to `lib/index.ts` in `vite.config.ts` and
  `tsconfig.json`). A lint rule fails any import from `lib/` into `src/`.
- `lib/index.ts` is the whole public surface. Anything not exported there is internal.
- The placeholder scene lives in `lib/examples/`. It is the library's worked example and the
  fixture for the browser tests. `src/main.ts` may show it (`/?scene=test`).
- `engine/Data.ts` and the generated `data-types.ts` are project code (`src/data/`): they know
  the pipeline's tables. The library has no data loader; a scene uses `d3.csv` / `d3.json` or its
  own loader.
- The move of `pipeline/`, `capture/`, `collector/`, `eda/`, `scripts/` into `tools/` and of the
  data folders into `data/` changes: `justfile`, `pyproject.toml`, `biome.json`,
  `.github/workflows/collect-menus.yml` (it runs `main/collector/…`), area READMEs, and paths
  inside the pipeline. `just data-check` and `just data-test` must pass unchanged afterwards.
  The `collected-data` branch's own layout is not touched.
- Zane's untracked `annotations/diet/gold/ingredient_review.v1.csv` is not in git, so the move
  does not carry it. It has to be moved by hand to `data/annotations/diet/gold/` after the merge;
  ask before touching it.

### 3.1 Inside `lib/`

```
lib/index.ts          the public surface
lib/Scene.ts          the class a project extends; lib/mount.ts starts one
lib/world/            3D nodes for D3: SceneNode, SceneDocument, tags/ (one file per tag),
                      pointer events, html and text nodes
lib/walk/             the walk behaviour: input, movement, zones, guided moves
lib/overlay/          the HTML layer over the view and its stylesheet
lib/a11y/             the accessible twin tree, start screen, move buttons, preferences
lib/markdown/         the explainer component, the fence parser, the Vite plugin
lib/render/           Renderer, SceneAssets, Manifest (scene.json), reduced motion
lib/debug/            the debug view, the flash meter
lib/examples/         DemoRoom and its explainer: PLACEHOLDERS
lib/README.md         the API, for people
```

Internals stay classes where a class reads best (`SceneNode`, `Renderer`). The public surface
follows D3's conventions (§4).

## 4. What you write

```ts
import * as d3 from "d3";
import { Scene } from "d3-scene";
import intro from "./intro.md";
import { demoBarChart } from "./demoBarChart";

export class DemoRoom extends Scene {
  static readonly manifestUrl = "./scenes/test/scene.json";

  // ---- State: plain fields
  seed = 0;
  hovered: string | null = null;
  step = 0;

  // ---- Reusable pieces, configured the D3 way
  private readonly chart = demoBarChart().on("hover", (id) => this.highlight(id));
  private readonly intro = intro().on("linkclick", (href) => this.goTo(href));

  // ---- Once: put the fixed structure in place, connect events, draw
  override build(): void {
    this.overlay.append("aside").attr("class", "d3s-panel d3s-right")
        .append("svg").attr("class", "chart");
    this.overlay.append("section").attr("class", "d3s-panel d3s-left d3s-scroll explainer");

    this.walk.on("zone", (id) => this.arrive(id));
    this.draw();
  }

  // ---- State → rows → joins. Call it after any change of state.
  private draw(): void {
    const rows = this.rows();

    this.world.select("#warmer-1").selectAll("box")
        .data(rows, (d) => d.id)
        .join("box")
        .attr("fill", (d) => (d.id === this.hovered ? "white" : d.colour))
        .attr("aria-label", (d) => `${d.id}: ${d.value}`)
        .on("pointerenter focus", (event, d) => this.highlight(d.id))
        .on("click", (event, d) => this.select(d.id))
      .transition().duration(600)
        .attr("height", (d) => metres(d.value));

    this.overlay.select("svg.chart").datum(rows).call(this.chart);

    this.overlay.select(".explainer")
        .datum({ place: this.placeName(), count: rows.length })
        .call(this.intro.section(this.step), this);
  }

  private goTo(view: string): void {
    this.camera.transition().duration(800).call(this.walk.to, view);
  }
}
```

and in `src/main.ts`: `await d3s.mount(DemoRoom, "#app", { debug })`.

Rules, in place of the old ones:

1. **One `Scene` subclass per space.** State is plain fields; methods change state and end in
   `draw()`; `draw()` is the only place anything is drawn.
2. **Everything you draw on is a selection**: `this.world` (3D), `this.overlay` (HTML and SVG
   over the view), `this.camera`. There are no `panel()`, `label()` or `layer()` methods.
3. **A reusable piece is a function for `selection.call()`**, made by a factory and configured
   with chained getter/setters and `.on()`, exactly like `d3.axisLeft()` or `d3.brush()`. Data
   reaches it through `.datum()` / `.data()`. The library provides none to extend; it documents
   the convention and its examples follow it.
4. **Per-frame work is `d3.timer`.** The library's frame loop flushes D3's timers, so
   `Scene.tick()` goes away.
5. One class or one component per file; pure calculations are plain functions.

## 5. The public surface

### 5.1 `Scene`

| Member | What it is |
|---|---|
| `static manifestUrl` | Which `scene.json` this scene is drawn in. |
| `world` | Selection of the root 3D node. Each anchor in `scene.json` is a `<group id="…">` under it: `this.world.select("#warmer-1")`. |
| `overlay` | Selection of the one HTML layer covering the view. Append anything; place it with CSS. Its direct children take clicks; the layer itself lets them through to the scene. |
| `camera` | Selection of the `<camera>` node. Attributes `x`, `z`, `yaw`, `pitch` read and transition like any other. |
| `walk` | The walk behaviour (§5.3). |
| `manifest` | `scene.json` as loaded: anchors, views, floor plan. |
| `prefers` | What the reader asked for: `reducedMotion`, `moreContrast`, `forcedColors`, `moveButtons`, and `.on("change", …)` (§9). |
| `announce(text)` | Says `text` to screen readers through a polite live region. |
| `cutout(id, on)` | Switches one of `scene.json`'s cutouts of the scan. |
| `build()` | Called once after the space has loaded. May be `async`. |

`d3s.mount(SceneClass, target, { debug? })` loads the space, shows the start screen (§9.1),
constructs the scene and returns it.

Overlay placement is CSS only. The library's stylesheet offers classes: `d3s-panel` with
`d3s-top | d3s-left | d3s-right | d3s-bottom` (the current four edge panels, stacking along the
bottom on a narrow view), `d3s-scroll` (a pane that scrolls itself; see §8), `d3s-sr-only`.
Anything else is your own CSS.

### 5.2 3D tags and attributes

Tags: `group`, `box`, `cylinder`, `sphere`, `plane`, `mesh`, `model` as now, plus:

| New tag | Written like | Notes |
|---|---|---|
| `text` | `.append("text").text(d => d.name).attr("font-size", 0.08).attr("text-anchor", "middle")` | Drawn in the world, so the scan and marks can hide it. `.text()` works on this tag only. |
| `line` | `.attr("x1", …)…attr("z2", …).attr("stroke", "white").attr("stroke-width", 2)` | Width in pixels (three's `Line2` add-on). |
| `html` | `.append("html").attr("y", 1.35)` then `.append("svg")…` below it | §5.4 |
| `camera` | `this.camera` | One per scene; made by the library. |

Attributes follow SVG's names where SVG has one: `fill` (was `color`), `stroke`,
`stroke-width`, `opacity`, `font-size`, `text-anchor`, `visible`, `id`, `class`; position and
size as now (`x y z`, `width height depth`, `position`, `rotation`, `scale`); `u-<name>` for a
shader uniform; and the accessibility attributes of §9.2.

**Your own tag:**

```ts
d3s.tag("tray", {
  create: () => new THREE.Mesh(trayGeometry, new THREE.ShaderMaterial({ … })),
  attributes: {
    fullness: {
      get: (object) => object.material.uniforms.fullness.value,
      set: (object, value) => { object.material.uniforms.fullness.value = Number(value); },
    },
  },
});

this.world.select("#warmer-1").selectAll("tray").data(rows).join("tray")
    .transition().attr("fullness", (d) => d.share);
```

The built-in tags are registered through the same call, one file each in `lib/world/tags/`, so
each is a worked example. A custom tag gets the common attributes (position, visibility, class,
accessibility) without writing them. `lib/examples/` has one shader-backed placeholder tag.

### 5.3 `walk`: a behaviour, like `d3.zoom()`

```ts
this.walk.on("move", (pose) => …);      // whenever the reader's position or direction changes
this.walk.on("zone", (id) => …);        // entering or leaving an anchor's trigger circle
this.walk.on("facing", (id) => …);      // which anchor the reader is looking at
this.walk.pose();                       // { x, z, yaw, pitch }

this.camera.transition().duration(800).call(this.walk.to, "counter");   // a guided move
this.camera.call(this.walk.to, { x: 0, z: 1, yaw: 0, pitch: 0 });       // a jump
```

- "move" is new and is what lets a scene follow the walk the D3 way: put the pose through a
  scale (`d3.scaleThreshold`, `d3.bisector`) and redraw when the answer changes.
- `walk.to` takes a view name from `scene.json` or a pose, and turns the short way round.
  Duration, easing, delay, interruption and `"end"` are D3's transition API.
- The event now called "focus" is renamed "facing", because "focus" means keyboard focus in §9.

### 5.4 HTML in the 3D world

An `html` node is a node of the 3D tree like a box: it joins, takes position, rotation and scale
in metres, transitions, and moves with its parent. Below it is ordinary DOM:

```ts
const card = this.world.select("#warmer-1").append("html").attr("y", 1.35);
card.append("svg").datum(rows).call(this.chart);
```

- It is drawn with CSS 3D transforms (three's `CSS3DRenderer`), so it sits in the same
  perspective as the scan and can be turned to any angle. One CSS pixel is one millimetre at
  `scale` 1.
- `.attr("face", "camera")` keeps it turned toward the reader. `.attr("size", "screen")` also
  keeps it a constant size on screen (what today's labels do).
- It is always in front of the scan and of 3D marks (accepted). Text that must be hidden by
  things uses the `text` tag.
- Its content is real DOM, so keyboards and screen readers reach it with no extra work.

### 5.5 Models, geometry, and reacting to the reader (added 2026-11-10 at Zane's request)

Zane: "we should be able to load arbitrary models, geometry, etc. through the d3-scene
abstractions … Not just statically positioned, but dynamically that can respond to user state
(e.g. where the user's camera/FOV is currently located in the scene)."

**Any model, anywhere, from a D3 chain.**

```ts
this.world.selectAll("model.tray")
    .data(trays, (d) => d.id)
    .join((enter) => enter.append("model").attr("class", "tray").attr("href", "./models/tray.glb"))
    .attr("position", (d) => d.at)              // world metres, e.g. [10, -3, 4]
    .attr("ry", (d) => d.turn)
    .attr("fill", (d) => colour(d.kind))
    .on("load", (event, d) => …);
```

- `href` is the URL of a glTF or GLB file (as on SVG's `<image>`). It replaces `src="id"`. A
  model is loaded on first use and cached; one listed in `scene.json` is loaded with the space
  and counts toward the loading bar. The node dispatches `load` or `error`.
- Appended to `this.world` its position is in the world's frame; under an anchor, in the
  anchor's.
- Arbitrary geometry stays `<mesh>` with `.property("geometry", …)`; a tag of your own is §5.2.

**Everything about it is an attribute**, so it joins, transitions and takes functions of data:

| Attribute | On | Meaning |
|---|---|---|
| `x y z`, `position`, `rx ry rz`, `rotation`, `quaternion`, `scale`, `size` | every node | as now |
| `matrix` | every node | The node's whole local transform as 16 numbers (`matrix.elements` of a `THREE.Matrix4`), for what the others cannot say (shear, mirror). While set it stands in for position, rotation and scale. |
| `fill`, `opacity` | meshes, text, models | On a model, tints every material; each node gets its own materials on first write, so one node's colour does not change another's. |
| `shading` | meshes, models | `"flat"` (unlit; the default for primitives), `"lit"` (the room's lights; a model's own materials are lit), `"toon"`. |
| `u-<name>` | a node with a shader material | a uniform |
| `face` | every node | `"camera"` keeps it turned toward the reader. |

`.property("material", m)` works on a model as on a `<mesh>` (it applies to every mesh in it),
which is where custom shaders go in.

**Reacting to where the reader is.** `this.walk.on("move", …)` fires whenever the position or
direction changes, so a scene keeps the pose it needs in a field and `draw()` computes
attributes from it like any other state. For the field of view: `this.walk.sees(point)` says
whether a world point is in view, and the `<camera>` node has a `fov` attribute. Anything that
must change every frame without a redraw is a `d3.timer`.

Not built now, but the natural next step if a design wants it: the named parts of a loaded
model as child nodes (`model.select("#lid").attr("rx", …)`).

## 6. Markdown explainers

```md
## Lorem ipsum

Dolor sit amet at [the counter](#warmer-1). You are at **{{place}}**, with {{count}} rows.

```d3
import { demoBars } from "./blocks"
```

---

## Second section

Sed do eiusmod tempor.
```

- **Build time.** A Vite plugin (`d3-scene/vite`) turns `intro.md` into a module. The Markdown
  is parsed once, during the build, with `marked`; no Markdown parser ships to the browser. Each
  `d3` fence becomes a real `import` in that module, so a wrong path or name fails the build with
  the file and line.
- **A block is an ordinary D3 component**: `export function demoBars(figure, scene: DemoRoom)`.
  The explainer calls `figure.call(demoBars, scene)` on a `<figure>` where the fence was, each
  time the explainer is called, so the block is a join like everything else. The same function
  can be used directly: `this.overlay.select(".x").call(demoBars, this)`.
- **The import is a factory**, like `d3.axisBottom`: `const explainer = intro()`.
  - `selection.datum(values).call(explainer, scene)` renders it. Extra arguments to `.call()`
    are handed on to every block.
  - `{{name}}` is filled from the bound datum on every call.
  - `---` splits sections. `explainer.section(i)` shows one; without it all are shown. Sections
    not shown stay in the DOM with `hidden`, so a block keeps what it drew.
  - `explainer.on("linkenter" | "linkleave" | "linkclick", (href) => …)`. Keyboard focus on a
    link counts as enter, and Enter as click.
- Output is semantic HTML (`<h2>`, `<p>`, `<a>`, `<figure>`).

### 6.1 VS Code plugin (`tools/vscode-d3-scene/`)

Inside a `d3` fence in a `.md` file: completion of relative paths and of the names a file
exports, an error underline for a missing file or export, go-to-definition, and TypeScript
highlighting. `just vscode-install` builds and installs it locally. The fence parser is one
function in `lib/markdown/`, shared by the Vite plugin and the editor plugin, so they cannot
disagree about what a fence means.

## 7. One scene: what is removed

`Page`, `HallPage`, `DemoArticle`, `ScrollSteps`, `BaseElement`, `Element2D`, `Element3D`,
`Emitter` (components use `d3.dispatch` directly), `Scene.panel()/label()/layer()/tick()`, the
"click to enter" panel, `article.css`, and the browser tests for the article and for embedding.
The scene assumes it owns the element it is mounted on.

## 8. Input: always the walk

- Arrow keys walk and turn from anywhere on the page. W A S D work only while the 3D view has
  keyboard focus (WCAG 2.1.4).
- The wheel walks, except over an element that scrolls itself (`d3s-scroll`, or anything with
  its own scrollbar), where it scrolls that element.
- Arrow keys go to a text field, a `<select>`, a slider, or a focused `d3s-scroll` pane while
  one of those has focus; `d3s-scroll` panes are focusable so a keyboard can scroll them.
- Drag looks around; touch walks and turns as now.
- No Escape mode and no keyboard trap: Tab always moves on.

## 9. Accessibility (library layer, WCAG 2.2 AA)

What the library can promise is that its own parts conform and that ordinary D3 written with it
gets accessible behaviour without extra code. Whether a finished page conforms also depends on
its content, which is checked with §9.5.

### 9.1 The start screen and what is opt-in

The library shows a start screen while the space loads: the scene's title, a Start button, and
an accessibility group. It replaces the old "enter" panel. A project may restyle it or supply
its own, as long as it keeps the group.

The opt-in works only under three conditions, which this spec treats as requirements:

1. **The start screen itself is fully accessible**: reachable and operable by keyboard, read
   correctly by screen readers, AA contrast, no motion. People who need the accessible mode must
   be able to choose it.
2. **What the browser already says is taken as the answer.** If the reader's system asks for
   reduced motion, more contrast or forced colours, the matching option starts switched on.
3. **Nothing harmful or invisible is behind the switch.** WCAG's non-interference rules apply to
   every version of a page: no keyboard trap, and no flashing above three per second, in either
   mode. And what costs sighted mouse users nothing is always on: keyboard access, the twin tree
   for screen readers, announcements, visible focus.

So the switches govern only what changes the look or feel:

| Option on the start screen | What it does | Starts on when |
|---|---|---|
| Reduce motion | Transitions and guided camera moves become cuts. | the browser asks for reduced motion |
| More contrast, calmer background | The scan is dimmed and desaturated behind marks and text; library parts use their high-contrast styles. | the browser asks for more contrast or forced colours |
| On-screen move buttons | Forward, back, turn left, turn right, and a "Go to" list of the named views (WCAG 2.5.7: an alternative to dragging). | a touch screen |

The choices are kept for the next visit, can be changed later from a small settings button the
library keeps on screen, and reach the scene as `this.prefers` so the project's own drawing can
respond.

### 9.2 3D marks for keyboards and screen readers

The accessibility attributes of HTML work on 3D nodes, in a join, as they would on SVG:

```ts
.attr("aria-label", (d) => `${d.name}: ${d.value}`)
.attr("role", "button")        // default: "button" if it has a click listener, else "img"
.attr("tabindex", 0)           // default for anything with a click listener
```

For every 3D node with a label or a click listener the library keeps a twin element in a
parallel, invisible DOM tree (groups become groups). The twin is placed over where the mark
appears on screen, so:

- Tab reaches the mark, a focus ring is drawn around it in the view, and a screen magnifier
  follows.
- Enter or Space on the twin dispatches `click` on the node. Gaining and losing focus dispatch
  `focus` and `blur`, so `.on("pointerenter focus", …)` treats hover and focus alike.
- A mark that takes focus while off screen is brought into view by turning the camera.
- A `text` node's string is mirrored automatically. An `html` node needs no twin.
- In development, a node with a click listener and no label logs a warning.

The canvas itself is hidden from screen readers; the twin tree carries the meaning.

### 9.3 Vision and photosensitivity

- Library parts (panels, focus rings, start screen, buttons) meet AA contrast, use relative
  units so text resizes, reflow at 320 px wide, and honour forced colours.
- The calmer scan is one multiplier on the scan's brightness and saturation; a scene may set
  the amount.
- The library's own effects never flash. With `?debug`, a flash meter samples a small copy of
  each frame and warns in the console when large areas flash more than three times a second. It
  is an approximation of WCAG 2.3.1 for developers, not a guarantee.

### 9.4 Structure

A skip link, a `<main>` landmark with the scene's title, loading and errors as `role="status"`,
a polite live region for `announce()`, and by default an announcement on entering a zone that
has a label in `scene.json`.

### 9.5 How it is checked

- `@axe-core/playwright` runs against the placeholder scene and the start screen in `e2e/`.
- Unit tests for the twin tree: what gets a twin, its role and name, focus and activation.
- `docs/accessibility.md`: a manual checklist for what tools cannot judge (keyboard-only
  walk-through, a screen-reader pass, reduced motion, 200 % text, 320 px width, forced colours).

## 10. The placeholder scene (`lib/examples/DemoRoom`)

One full-window scene with lorem ipsum and made-up numbers, showing each capability once: a 3D
join with transitions; a chart component in a panel; an explainer with two sections, a link to
an anchor, `{{values}}` and a D3 block; an `html` card in the world; a 3D axis made of `line`
and `text`; the shader-backed custom tag; a guided camera move; something that follows
`walk.on("move")` through a D3 scale; labels and focus on every interactive mark. It is a
pattern to copy, not a design proposal.

## 11. To prove before building on it

Each of these is a small throwaway prototype first; if one fails, the fallback is named.

1. **D3 crossing from an `html` scene node into real DOM** (`append`, `select`, `selectAll`,
   `join`, `transition`, events below the node). Expected to work by giving the node the real
   document and the XHTML namespace. Fallback: an overlay element kept in place by a `pin()`
   behaviour.
2. **`CSS3DRenderer` lining up with the Spark canvas** at every size and pixel ratio.
3. **3D text** as a canvas texture on a plane (no new dependency) being sharp enough close up.
   Fallback: the `troika-three-text` package.
4. **The calmer scan**: whether Spark exposes a colour multiplier on a splat mesh. Fallback: a
   dark translucent plane behind marks.
5. **Twin positions** staying correct while walking, at a few hundred marks.

## 12. Build order

Each step is merged only with `just check`, `just e2e`, `just data-check` green.

1. Repo move with no behaviour change: `tools/`, `data/`, `lib/` and `src/`, the alias and the
   lint rule, the README skeleton. (Opus builder; mechanical.)
2. The prototypes of §11.
3. Library surface: `Scene`, `mount`, `world` / `overlay` / `camera`, `walk`, always-walk
   input, the page layer removed, the placeholder scene rewritten. (Lead writes this.)
4. Tags: the registry, `text`, `line`, `html`, the shader placeholder.
5. Accessibility: start screen, twin tree, move buttons, preferences, calmer scan, flash meter,
   axe in the browser tests, the checklist.
6. Markdown: the component, the Vite plugin, the placeholder explainer.
7. The VS Code plugin. (Opus builder.)
8. Docs: `docs/architecture.md`, `lib/README.md`, `docs/accessibility.md`, `README.md`,
   `CLAUDE.md`, this folder's index.

## 13. Calls made here, confirmed with the rest of the spec on 2026-11-10

1. A block's signature is `(figure, scene)`, passed by `selection.call`'s extra arguments,
   where the approved preview showed `figure.scene`. It makes a block an ordinary component.
2. The `.md` import is a factory (`intro()`), not a ready component.
3. `walk`'s "focus" event is renamed "facing".
4. Unit tests live in `tests/lib/` and `tests/src/` (keeping the earlier choice of `tests/`).
5. New development dependencies: `marked` (build time only), `@axe-core/playwright`, and the
   VS Code packaging tool for the plugin.
6. The VS Code plugin is an ordinary extension using VS Code's own provider API, not a separate
   language-server process. The reader sees the same hints either way; it is less code.
7. 3D text is a canvas texture unless prototype 3 says otherwise.
8. A small settings button stays on screen so the start-screen choices can be changed later.
9. `Data` moves to the project, and `Scene` no longer has `this.data`.

## 14. As built (2026-11-11)

What the build did differently from the sections above, and what it settled.

**The §11 prototypes.**
1. D3 crosses from an `html` node into real DOM with no patching: the node answers `ownerDocument`
   and `namespaceURI` with the browser's, and hands child operations to its element
   (`lib/world/HtmlNode.ts`). `append`, `select`, joins, `.text()`, `.style()` and events all work
   below it. A browser test checks it.
2. `CSS3DRenderer` lines up with the Spark canvas: the test places an `html` node and finds it
   within 3 px of where its 3D position projects.
3. 3D text is a canvas texture, cut out at half transparency so it sorts against the scan. No new
   dependency.
4. Spark has a colour multiplier on a splat mesh (`recolor`). "More contrast" uses it to dim the
   scan. It does not desaturate: that would need a custom shader in Spark, and was left out.
5. Twins are placed every frame from each mark's bounding box. Fine at the placeholder's size;
   not measured at several hundred marks.

**Differences from the text.**
- §3: the library is `lib/` itself (alias `d3-scene` → `lib/index.ts`, `d3-scene/*` → `lib/*`),
  not `lib/d3-scene/`. Folders inside it: `world/`, `walk/`, `a11y/`, `markdown/`, `render/`,
  `debug/`, `examples/`, `styles/`. There is no `lib/overlay/`: the overlay is one element made
  in `SceneView.ts` and styled in `styles/scene.css`.
- §5.1: `SceneView` is still the class that runs a scene (`lib/SceneView.ts`), internal to the
  library; `mount()` constructs it. A scene has it as `this.view`, for tests.
- §5.2 and §5.5: `.attr("matrix", …)` takes 16 numbers. d3's typings do not let an attribute be an
  object, and in a transition they do not take an array either, so a vector there is a string.
- §5.3: `walk.pose()`, `walk.zone()` and `walk.facing()` are methods. `walk.sees(point)` exists.
- §5.4: an `html` node has `size="screen"` (which also faces the reader). There is no separate
  `face` value for it beyond the common `face="camera"`. Screen sizing uses camera depth and
  compensates for parent scale, so moving a label off axis does not enlarge it.
- §5.5: `model` announces `error` with `event.message`, the name the browser's own error events
  use, so that d3's typings accept it.
- §6: the placeholder's files are `lib/examples/demo-explainer.md` and `demo-blocks.ts`. A fence
  may import several blocks; each becomes its own `<figure>`. Text after `d3` on the fence's first
  line is the figure's caption. Fences must be at the document's top level (not inside a list
  or quote); backticks and tildes are accepted. Literal examples inside another code fence are
  left as code. Blocks from different modules may share an export name.
- §6.1: the editor plugin finds a module's exports by scanning its text, not with the TypeScript
  compiler; `export * from` is not followed. It has unit tests for its logic and packages to a
  `.vsix`, and has **not** been tried in a VS Code window.
- §9.1: the start screen's switches are "Reduce motion", "More contrast" and "On-screen move
  buttons". The button that reopens it reads "Accessibility". The move pad also has "Look up"
  and "Look down" buttons, covering vertical drag without a pointer gesture. A tap that occurs
  entirely between frames still takes a step. Opening the dialog cancels held input and guided
  moves; Tab stays within its controls, and Escape closes it. Storage failure does not prevent
  a choice taking effect for the current visit.
- §8: Ctrl-wheel (including trackpad pinch) and Meta-wheel are left to browser zoom.
- §9.2: twins live in `.d3s-marks`, which is also what holds the keyboard focus for "the 3D view".
  The canvas is `aria-hidden` and not focusable. The layer has `role="group"`, not
  `role="application"`: a screen reader can still read the marks in its browse mode, and walks
  with the move buttons.
- §9.3: the library's own parts were checked with axe, not at 320 px by hand; that is on the
  checklist in `docs/accessibility.md`.
- §13.5: the dependencies added are `marked` and `@axe-core/playwright` in the root, and
  `@types/vscode`, `@vscode/vsce`, `esbuild`, `typescript`, `@types/node` in the extension's own
  `package.json`.

**Known gaps.**
- Two reference CSVs (`data/annotations/variables.csv`,
  `tools/pipeline/reference/known_defects.csv`) and a few strings that end up in generated files
  still name pre-move paths. Changing them changes the data build's hashes; fix them at the next
  data rebuild.
- `vite.config.ts` and the two files it reaches (`lib/markdown/vite.ts`, `compile.ts`) import with
  the `.ts` extension written out. Vite's config loader asks for that; keep it when editing them.
- Still deferred from before: an overhead camera, a second live view, animated crowds; and the
  named parts of a model as child nodes.
