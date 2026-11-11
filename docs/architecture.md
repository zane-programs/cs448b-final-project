# Architecture spec: the medium

Status: 2026-11-10, revision 4 (matches the Step 0 skeleton commit). Reconciled with `docs/research/02-3d-capture.md` and with the
owner's decisions (literal D3 on scene objects; readable code first; Cloudflare hosting; whole-hall
scan; mount into any container; data pipeline specified elsewhere).

Audience: builder agents working in parallel git worktrees. §13 holds the shared types verbatim.

This document designs the **medium**, an engine in which data-driven 3D elements and 2D charts are
written as ordinary D3. It does not design the visualization. Every example is a **placeholder**.

**The rule that outranks the rest:** the owner and the course staff (who know D3 and a little
three.js) must be able to read, debug and grade this code. Prefer the obvious design to the
efficient one unless a measured number forces otherwise. A small number of files with clear names,
each of which reads top to bottom.

Schedule: design review Nov 30 / Dec 2, final due Dec 10, 2026. The foundation (§12) is sized to
merge by Nov 16.

Legend: **[spike]** = I ran it (code in the scratch dir, §15). **[docs]** = read in docs or source,
not run. **[unverified]** = reasoned, not checked.

---

## 0. Decisions at a glance

| Topic | Decision |
|---|---|
| Splat renderer | Spark `@sparkjsdev/spark@2.4.0` on `THREE.WebGLRenderer`, `three@0.186.1`. Fallback: three.js's `GaussianSplat` addon (WebGPU only). |
| Scene delivery | `.rad` LoD files loaded with `paged: true`; up to about 6 files, **150 MB** total. Scanned objects are hidden with runtime cutouts. No occluder meshes. |
| D3 ↔ Three | **Real `d3-selection` and `d3-transition` operate on a small virtual DOM of scene nodes.** One node is one three.js object. `.attr("height", …)` writes straight to it. |
| Animation | One mechanism: `d3-transition` on `d3-timer`, for scene nodes, SVG charts and camera moves alike. |
| App shape | Custom TypeScript, no framework, about 14 source files. One plain state object; one frame loop in `app.ts`. Mounts into any container element. |
| Scene description | One `scene.json` in a right-handed, +Y up, metric frame. |
| Navigation | Keyboard, drag-look, wheel; one-finger drag on touch. Visible cursor, no pointer lock. Input only while the canvas has focus. |
| Data | Static JSON under `public/data/` plus a catalog. The pipeline that produces it has its own spec. |
| Tooling | pnpm, Vite 8, TypeScript 7 strict, Biome, Vitest, Playwright. Site on Cloudflare Pages, scene binaries on R2. Local commits only. |

---

## 1. How to read this codebase

Builders must keep this section true. If a change makes it false, the change is wrong or this
section gets updated in the same commit.

1. **Entry point:** `src/main.ts` finds the container element, reads URL options and calls
   `mount()`.
2. **The frame loop is one function**, `frame()` in `src/app.ts` (§4.3). Everything that happens
   per frame is called from there, in order, by name.
3. **Where a D3 chain turns into pixels:** `src/scene-dom.ts`.
   `selection.attr("height", 1.2)` → D3 calls `node.setAttribute("height", 1.2)` →
   `SceneNode.setAttribute` is one `switch` → `this.object.scale.y = 1.2` → the next `frame()` calls
   `renderer.render`. There is no intermediate representation.
4. **Where the visualization lives:** `src/exhibits/*.ts`. Each file is ordinary D3: joins on scene
   nodes and on SVG, side by side.
5. **Where data comes from:** `public/data/*.json`, loaded by `src/data.ts`, described by
   `public/data/catalog.json`.
6. **Where the scan comes from:** a `scene.json` (§5), loaded by `src/scene-loader.ts`.

Comment policy: explain **why**, in plain language, at the few places that are not obvious:

- the list of DOM members D3 needs from a scene node, and that the list comes from D3's source;
- why `frame()` calls `timerFlush()`;
- the splat compositing rules (§2.3);
- why `getAttribute` returns strings;
- the one type cast that lets D3's typings accept a scene node.

No comment restates the code. If a file passes about 400 lines, stop and ask the lead before adding
more.

---

## 2. Splat rendering

### 2.1 Choice: Spark 2.4.0

Spark is the only maintained option that plugs into an ordinary three.js scene and `WebGLRenderer`,
has LoD with range-request streaming, can hide splats at runtime, and runs on phones. MIT, backed
by World Labs, six releases from April to October 2026. **[docs]**

Consequence: Spark needs `WebGLRenderer`, so **custom shaders are GLSL** (`ShaderMaterial`), not
TSL.

| Rejected | Why |
|---|---|
| mkkellogg/GaussianSplats3D 0.4.7 | Unmaintained since Jan 2025; its README points to Spark. |
| three.js `GaussianSplat` addon (r186+) | `WebGPURenderer` only; no LoD, streaming or editing. It is the fallback because it keeps three.js. |
| Spark Radix 0.0.1, Gaussian Splat Lite 1.0 | Experimental or weeks old. |
| PlayCanvas engine | A different engine. Its offline tools are still used by the capture lane. |

### 2.2 What the spikes showed

Spark 2.4.0, three 0.186.1 and 0.187.0, headless Chromium on an M1 Pro.

| Claim | Result |
|---|---|
| Opaque mesh in front of splats hides them | Pass. |
| Opaque mesh behind a splat surface is hidden by it | Pass. On a real 301k-splat scan, a mesh 0.6 m behind the surface left the pixel unchanged. |
| Two `SplatMesh` objects sort against each other | Pass. |
| `SplatEdit` box or sphere removes splats at runtime | Pass, with on-load LoD, prebuilt `.rad`, and `paged: true`. |
| 40 box cutouts on about 2.9M splats (three paged `.rad`) | Still 60 fps, with and without `pagedExtSplats`. Phones **[unverified]**. |
| Blended transparent mesh | **Order-dependent**: wrong whenever it draws on the wrong side of the splat pass. |
| `alphaHash: true` mesh | Correct in both directions; looks dithered. |
| Depth-only mesh in front of a splat surface | **Punches a hole** in the scan. |
| `build-lod --quality` | 4 s for 301k splats; **2 min 44 s for 982k** (single-threaded). A real SH2 scan of 982k splats gave a 17.7 MB `.rad` (18 MB per million). |
| `build-lod --cluster-sh` | 20 minutes for the same 982k file (17 of them clustering). The clustered `.rad` loads and renders pixel-identically to the plain one. On this file the clustering was lossless and saved 0.2%, so this proves the format path, not the look of a lossy codebook. |
| Vite dev and production builds with Spark | Pass with no config. three + Spark: 1.09 MB gzip. |
| Software WebGL (SwiftShader) | A small synthetic scene passes; a 301k-splat scan is too slow. |
| Spark under Playwright's installed clock | Loads and renders. |

Why compositing behaves this way: Spark draws all splats as one transparent mesh with
`depthTest: true`, `depthWrite: false`. three.js draws opaque objects first, so splats are tested
against opaque depth and blended over what is behind them, but never write depth. **[docs + spike]**

### 2.3 Compositing rules

1. Scene nodes are **opaque by default**; that composites correctly with the scan in both
   directions.
2. A node with `opacity < 1` is drawn blended, after the splats, without writing depth. It is
   smooth but shows through any scanned surface in front of it. Use it for marks that float in open
   air. For translucency that must be occluded correctly, give the node a material with
   `alphaHash: true` instead.
3. Never render depth-only occluders.
4. Never call `SplatMesh.raycast` at runtime (it scans every splat on the CPU).
5. `renderer.toneMapping = NoToneMapping` and primitives use `MeshBasicMaterial`, so a D3 colour
   string appears on screen as that exact colour. **[spike]**
6. Marks behind **thin** scanned features (guard frames, chair backs, railings) can show through,
   because the scan is not solid there. Place marks in front of or on top of scanned surfaces, or
   behind solid counter fronts. Where a mark must sit behind something thin, cut that feature out
   and replace it with a model.

### 2.4 Renderer settings

| Setting | Value | Note |
|---|---|---|
| `WebGLRenderer` | `antialias: false`, `powerPreference: "high-performance"` | MSAA does nothing for splats. **[docs]** |
| Pixel ratio | `min(devicePixelRatio, 1.5)` | One constant. |
| LoD draw budget | Spark's default (2.5M desktop, 1.5M iOS) | **[docs]** |
| `pagedExtSplats` | `true` | Float32 positions in the GPU pool. With the default float16, positions step by about 1.6 cm at 16–32 m from the origin, and the far corners of the hall are about 30 m out. Visual need **[unverified]**; the capture lane's pilot tests it. |
| `maxPagedSplats` | 8,388,608 on desktop; 3,145,728 on a phone | Multiples of 65,536. At 32 bytes per splat that is about 270 MB and 100 MB of GPU memory. Starting values **[unverified]**; tune on the real scan. |
| Anti-aliasing | from `scene.json` | `antialiased: true` → Spark's default (`blurAmount: 0.3`, `preBlurAmount: 0`); `false` → the reverse. One setting for the whole scene. **[docs]** |
| SH degree | `maxSh.desktop` / `maxSh.phone` from `scene.json` | `splatMesh.maxSh = n; splatMesh.updateGenerator()`. **[docs]** |
| Camera | Vertical FOV 60° (75° when the container is portrait), near 0.05 m, far 200 m | |

"Phone" means `matchMedia("(pointer: coarse)")` matches. It changes only the two values above.
There is no tier system.

Loading: `.rad` → `new SplatMesh({ url, paged: true })`; anything else (the test and dev scenes
only) → `new SplatMesh({ url })`, drawn whole with no levels of detail. Await `initialized`, which
means the file's data is ready, not that anything is on screen yet; for a paged file it resolves
before any byte is fetched, so the loader also awaits the `.rad` header (`mesh.paged.getRadMeta()`)
to turn a wrong URL into an error.

Why not `lod: true` for non-paged files (found by Lane A on Spark 2.4.0): about one load in four,
a level-of-detail update that arrives before the first one was drawn is dropped
(`SparkRenderer.updateLodIndices`), and the view stays on the coarsest level, one grey blob over
everything, until the camera moves. Paged `.rad` files take a different path and are not affected,
and the real scan ships as paged `.rad`.

Cutouts: one `SplatEdit({ rgbaBlendMode: MULTIPLY, softEdge })` per cutout holding one
`SplatEditSdf({ type: BOX | SPHERE, opacity: 0 })`, added to the three.js scene. For a box,
`sdf.scale` is the **half**-extents **[spike]**. A cutout is toggled by adding or removing its
`SplatEdit` (adding at runtime **[spike]**; removing **[unverified]**).

---

## 3. D3 drives the scene

### 3.1 Design

Real `d3-selection` and `d3-transition` run, unmodified, on **scene nodes**: small TypeScript
objects that implement the part of the DOM `Element` interface D3 uses. Each scene node owns exactly
one three.js object and writes to it directly.

```ts
ctx.scene.select("#S03-W2")                       // an anchor is a <group> node with that id
  .selectAll("box").data(rows, d => d.id)
  .join("box")
    .attr("x", (d, i) => i * 0.18)
    .attr("color", d => colour(d.group))
  .transition().duration(600)
    .attr("height", d => height(d.value));
```

Why virtual nodes and not real custom elements in a detached document: D3 passes the raw value to
`setAttribute`, so numbers stay numbers on every animated frame **[spike]**; the whole layer runs in
Node unit tests with no DOM library **[spike]**; and there is no second tree to mirror.

`ctx.scene` is `d3.select(rootNode)`. Exhibits start from it and never need anything but D3
methods. Strings passed to the global `d3.select("…")` still query the HTML document, as usual.

### 3.2 The DOM surface D3 needs (the contract for `SceneNode`)

This list was produced by running d3-selection 3.0.1 and d3-transition 3.0.2 against nodes wrapped
in a recording `Proxy` **[spike]**, plus two members found by reading the source **[docs]**.
Implement these and nothing more.

| Kind | Members |
|---|---|
| Properties D3 reads | `ownerDocument`, `namespaceURI` (any constant that is not the XHTML namespace), `parentNode`, `firstChild`, `nextSibling`, `previousSibling`, `children`, `firstElementChild` |
| Must be `undefined` | `classList` (D3 then falls back to the `class` attribute) |
| Properties D3 creates | `__data__`, `__on`, `__transition`. Do not declare them: D3 tests `"__data__" in node`. |
| Methods | `appendChild`, `insertBefore`, `removeChild`, `querySelector`, `querySelectorAll`, `matches`, `getAttribute`, `setAttribute`, `removeAttribute`, `addEventListener`, `removeEventListener`, `dispatchEvent`, `compareDocumentPosition` |
| Must throw a clear error | `style` (getter), `textContent` and `innerHTML` (get and set), `cloneNode` |
| On the document | `createElementNS(uri, name)`, and `defaultView.CustomEvent` (used only by `selection.dispatch`) |

Not needed: `createElement`, `documentElement`, `childNodes`, the `*AttributeNS` methods.

Implementation notes that the spike forced:

- Children are a **doubly linked list**. `selection.join` calls `selection.order`, which calls
  `compareDocumentPosition` once per node; with an array and `indexOf` that is quadratic.
  `compareDocumentPosition(other)` returns 4 if `other` follows, 2 if it precedes; check
  `this.nextSibling === other` first.
- `getAttribute` returns a **string** (or `null`), as in the DOM. D3 compares the current and target
  values as strings to skip no-op tweens, and coerces the start value itself.
- Attribute names cannot contain a colon: D3 strips an unknown `prefix:` before calling us.
  **[docs]**

Selectors: `*`, `tag`, `.class`, `#id`, and compounds such as `box.hot` or `group#S03.anchor`.
Anything else (descendant combinators, commas, `[attr]`, pseudo-classes) throws
`unsupported scene selector`.

What works **[spike, 11 tests]**: `select`, `selectAll`, `selectChild`, `selectChildren`, `filter`,
`data` with keys, `join` (all three forms), `enter`, `exit`, `merge`, `append`, `insert`, `remove`,
`order`, `sort`, `raise`, `lower`, `attr`, `classed`, `property`, `datum`, `each`, `call`, `on`,
`dispatch`, `transition`, `interrupt`; and on transitions `attr`, `attrTween`, `tween`, `delay`,
`duration`, `ease`, `on`, `remove`, named transitions, and interruption from the on-screen value.

Unsupported on scene nodes, failing loudly: `.style()`, `.styleTween()`, `.text()`, `.textTween()`,
`.html()`, `.clone()`, unknown tags, unknown attributes, unsupported selectors, and appending a
child to a primitive. Text in the scene is an overlay label (§7), not a scene node.

**Found when the plain one-object-per-node version was built** (all covered by tests in
`src/scene-dom.test.ts`):

- `compareDocumentPosition` answers for full document order, not only for siblings. A join over
  nodes under several parents otherwise re-parents them silently.
- On a **transition**, pass vectors as `"x,y,z"` strings: d3-transition's typings reject arrays.
  Arrays are fine on a plain selection.
- `color` reads back as `rgb(r,g,b)`, whatever string was set.
- `.attr(name, null)`, or an accessor that returns `null` or `undefined`, reaches
  `removeAttribute`, which throws for everything except `id` and `class`.
- The event a scene listener receives is typed by D3 as a DOM event. To read `event.point`, write
  `event as unknown as SceneEvent`. `d3.pointer(event)` gives canvas pixels for `click`; for hover
  events use `d3.pointer(event, canvas)`.
- `scene-dom.ts` came to about 560 lines, mostly the two attribute `switch` statements and their
  comments. The lead accepted that in place of the 400-line guide, because splitting the switches
  would cost more readability than the length does.

### 3.3 Tags

A plain table in `scene-dom.ts`; adding a tag is adding a line. There is no registration API.

| Tag | three.js object | Notes |
|---|---|---|
| `group` | `Group` | The only tag that may have children. Anchors and the root are groups. |
| `box` | `Mesh`, unit cube | **Base on y = 0**, centred in x and z, so `height` grows upward. |
| `cylinder` | `Mesh`, unit cylinder | Base on y = 0, diameter 1. |
| `sphere` | `Mesh`, unit sphere | Centred, diameter 1. |
| `plane` | `Mesh`, unit square | In the local XY plane, centred, double-sided. |
| `mesh` | `Mesh`, empty | Supply `.property("geometry", g)` and `.property("material", m)`. This is where custom shaders go. |
| `model` | `Group` | `.attr("src", id)` adds a clone of the `scene.json` model with that id. |

Every primitive gets its **own** `MeshBasicMaterial`, so colour and opacity are per node.

### 3.4 Attributes

`setAttribute` is one `switch`. Values are read from and written to the three.js object; the node
keeps no copy.

| Attribute | Writes to | Transition behaviour |
|---|---|---|
| `x`, `y`, `z` | `object.position` (metres, local to the parent) | Number: `interpolateNumber`, stays a number. The fast path. |
| `width`, `height`, `depth` | `object.scale.x/y/z` | Number. |
| `scale` | all three scale components | Number. |
| `rx`, `ry`, `rz` | `object.rotation` (radians, XYZ order) | Number. |
| `opacity` | `material.opacity`, and the blending flags of §2.3 rule 2 | Number. |
| `u-<name>` | `material.uniforms[name].value` (numeric uniforms of a `mesh`) | Number. |
| `color` | `material.color.set(value)` | Any CSS colour string: `interpolateRgb`. D3 hands us an `"rgb(r, g, b)"` string each frame. |
| `position`, `size`, `rotation` | the three components at once, as `[x, y, z]` or `"x,y,z"` | `interpolateString`. About 3× the cost of scalars; fine for dozens of nodes. |
| `quaternion` | `object.quaternion`, as `[x, y, z, w]` | Not for transitions (components are interpolated independently). |
| `visible` | `object.visible` | Not interpolated. |
| `id`, `class` | the node (for selectors) | |
| `src` | `model` only | |

Why `scale` and `size` are separate: `interpolateString` pairs up the numbers in the start and end
strings, so a three-number target needs a three-number start. **[spike]**

`color`, `opacity` and `u-*` are valid on primitives and `mesh` only. `.property("geometry" |
"material", value)` works on `mesh` through ordinary accessors. For anything this table does not
cover, use `selection.each(function () { … })` and the node's `object` (allowed on `group`, `mesh`
and `model`; see §3.8 for why not on primitives).

### 3.5 Picking and events

`selection.on("click" | "pointerenter" | "pointerleave", (event, d) => …)` works on scene nodes as
on SVG, with `d` taken from `__data__` by D3 itself.

- Once per frame, if the pointer is over the canvas with no button down, `scene-events.ts` raycasts
  the scene-node objects and, if the manifest has one, the collision proxy. The nearest hit wins; a
  proxy hit means "nothing" (a mark behind a counter cannot be picked through it). Splats are never
  raycast.
- The hit object maps back to its node (`object.userData.node`, walking up for `mesh` and `model`
  children).
- When the hit node changes, `pointerleave` and `pointerenter` are dispatched with DOM semantics:
  each fires on every node left or entered, including ancestors, and does not bubble. `click`
  (pointer travelled less than 5 px) fires on the hit node and bubbles to the root.
- The event object is plain: `type`, `target`, `currentTarget`, `point` (world hit position),
  `sourceEvent` (the DOM `PointerEvent`), `stopPropagation()`. Because of `sourceEvent`,
  `d3.pointer(event)` returns canvas pixel coordinates. **[docs]**
- The canvas cursor becomes `pointer` over a node that has a listener, or whose ancestor has one.

**The store stays the single source of truth.** Listeners do not restyle anything themselves; they
call `state.set({ hover: … })`. Each exhibit's `update()` then redraws scene nodes and SVG from the
same state, so the two cannot disagree (§4.2).

### 3.6 Clock, sync and reduced motion

- **One animation mechanism.** Everything animated is a `d3-transition`: scene nodes, SVG, and
  guided camera moves (`d3.select(nav).transition("fly").tween(…)`; transitions on a plain object
  work **[spike]**, though d3's typings want `nav as unknown as Element` there). There is no
  separate tween or clock abstraction.
- **Sync.** `frame()` calls `d3.timerFlush()` immediately before `renderer.render`. D3 ticks
  transitions on its own `requestAnimationFrame`; the flush makes every transition current for this
  frame, so a 3D bar and its SVG twin show the same value in every rendered frame **[spike: equal in
  every sample]**. The side effect is that a running transition ticks twice per frame (once from
  D3, once from the flush). The values are identical and the cost is small (§3.7).
- **Reduced motion, in one place.** `src/reduced-motion.ts` wraps `transition.duration`,
  `transition.delay` and `selection.transition` from d3-transition so that every transition, scene
  or SVG, gets duration 0 and delay 0 while `prefers-reduced-motion` is set. About 15 lines, with a
  comment saying why it patches a prototype. **[spike]**
- **Deterministic tests.** d3-timer captures the `performance` object (and, in a browser,
  `requestAnimationFrame`) when its module loads. Therefore:
  - *Vitest:* `test/d3-clock.ts` installs fake timers once per test file (`setTimeout`,
    `setInterval`, `Date`; **not** `performance`, which Vitest would replace with a new object D3
    never sees) and stubs `performance.now` in place to follow the fake `Date`. `advance(ms)` is
    `vi.advanceTimersByTime(ms)` then `d3.timerFlush()`. Never uninstall mid-file: d3-timer keeps
    module state. **[spike]**
  - *Playwright:* call `page.clock.install()` **before** `page.goto()`, wait for the app to be
    ready, `pauseAt`, then `runFor(ms)`. Installing after load does not work **[spike]**. Fake
    frames land every 16 ms, so assert at the end of a transition or on relations, not on exact
    mid-flight values.

### 3.7 Costs accepted

One object per mark, strings for colours and vectors, and D3's per-node transition bookkeeping.
Measured, per frame, with **every** node mid-transition (the worst case), on an M1 Pro:

| Nodes | D3 ticks, two numeric attributes | D3 ticks with a colour added | three.js update and draw | Total |
|---|---|---|---|---|
| 100 | 0.03 ms | 0.1 ms | 0.9 ms | about 1 ms |
| 1,000 | 0.3 ms | 1.5 ms | 2.5 ms | 3–4 ms |
| 3,000 | 1.3 ms | 5 ms | 4.2 ms | 6–9 ms |
| 5,000 | 2.8 ms | 8 ms | 6.7 ms | 10–15 ms |
| 10,000 | 7.3 ms | 16 ms | 13.4 ms | 21–30 ms |

D3 columns: Node 24, including the double tick; the colour column adds three.js's own string
parser (0.5 µs per parse, measured). three.js column: headless Chromium at 2160 × 1350, one mesh
and one material per node. Nodes that are not transitioning cost D3 nothing; they still cost their
draw call. Running a chain once (join, scheduling, first tick) costs about 2 ms per 1,000 nodes.

Reading: **comfortable to about 1,500 marks on screen, workable to about 3,000 on a desktop, not
beyond.** Phones will be lower **[unverified]**. Anchors, stations, trays and their marks number in
the tens to low hundreds; one mark per distinct dish (about 3,300) is the stress case.

### 3.8 Instancing: a later, optional step

Not built now. If an exhibit needs more than about 1,500 marks on screen, sibling primitive nodes
under one parent can be backed by a single `InstancedMesh`, each node becoming a slot, with no
change to exhibit code. A prototype of that backing passed the same D3 test suite and cut the
three.js cost at 5,000 marks from 6.7 ms to 0.8 ms **[spike]**. D3's own per-node cost stays, so
10,000 animated nodes remain out of reach either way. Two rules keep the door open today: primitives
cannot have children, and exhibit code does not touch a primitive's `object`.

### 3.9 Worked placeholder: N boxes whose height is bound to a number

This type-checks against `@types/d3` 7.4.3 with TypeScript 7.0.2 **[spike]**.

```ts
// PLACEHOLDER exhibit. Not a design proposal.
import * as d3 from "d3";
import type { Exhibit, ExhibitContext } from "../types";

interface Row { id: string; group: string; value: number }

export function placeholderBars(ctx: ExhibitContext): Exhibit {
  const height = d3.scaleLinear().domain([0, 100]).range([0, 1.2]); // value → metres
  const colour = d3.scaleOrdinal<string, string>(d3.schemeTableau10);
  const hover = (key: string | null) =>
    ctx.state.set({ hover: key === null ? null : { layer: "bars", key } });

  // 3D: a group on an anchor. Local +Y is the anchor's surface normal.
  const bars = ctx.scene.select("#warmer-1").append("group").attr("class", "bars");
  // 2D: an ordinary SVG chart in a screen panel.
  const svg = d3.select(ctx.overlay.panel("right")).append("svg")
    .attr("width", 240).attr("height", 160);

  function drawData(rows: Row[]) {
    bars.selectAll<d3.BaseType, Row>("box")
      .data(rows, (d) => d.id)
      .join(
        (enter) => enter.append("box")
          .attr("x", (_d, i) => (i - 2) * 0.18)
          .attr("width", 0.12).attr("depth", 0.12).attr("height", 0)
          .on("pointerenter", (_event, d) => hover(d.id))
          .on("pointerleave", () => hover(null)),
        (update) => update,
        (exit) => exit.transition().duration(300).attr("height", 0).remove(),
      )
      .transition().duration(600).ease(d3.easeCubicOut).delay((_d, i) => i * 40)
      .attr("height", (d) => height(d.value));

    const x = d3.scaleBand(rows.map((d) => d.id), [0, 240]).padding(0.2);
    const y = d3.scaleLinear([0, 100], [160, 0]);
    svg.selectAll<SVGRectElement, Row>("rect")
      .data(rows, (d) => d.id)
      .join("rect")
      .attr("x", (d) => x(d.id) ?? 0).attr("width", x.bandwidth())
      .on("pointerenter", (_event, d) => hover(d.id))
      .on("pointerleave", () => hover(null))
      .transition().duration(600)
      .attr("y", (d) => y(d.value)).attr("height", (d) => 160 - y(d.value));
  }

  function drawHover(key: string | null) {
    const fill = (d: Row) => (d.id === key ? "white" : colour(d.group));
    bars.selectAll<d3.BaseType, Row>("box").attr("color", fill);
    svg.selectAll<SVGRectElement, Row>("rect").attr("fill", fill);
  }

  return {
    update(state, prev) {
      if (state.filters !== prev?.filters) drawData(makePlaceholderRows(state.filters.seed));
      drawHover(state.hover?.key ?? null);
    },
  };
}
```

---

## 4. App shape

**A custom TypeScript app with no UI framework.** One canvas, one frame loop, and D3 for both the
scene and the DOM. React or Svelte would add a second way of updating the page next to D3's.

### 4.1 Files

```
src/
  main.ts            entry: container, URL options, mount()
  app.ts             mount(): builds the pieces; contains frame()
  types.ts           every shared type (§13)
  state.ts           the state object: get, set
  scene-dom.ts       SceneNode, SceneDocument: the virtual DOM that D3 drives
  scene-events.ts    picking; pointer events on scene nodes
  reduced-motion.ts  the one place transition durations are zeroed
  renderer.ts        WebGLRenderer, Spark, camera, resize (context loss is handled in app.ts)
  scene-loader.ts    scene.json → splats, cutouts, models, proxy
  manifest.ts        scene.json validation (valibot schema)
  nav.ts             input, movement, zone and focus, flyTo
  nav-math.ts        pure functions: collision, zone, focus
  overlay.ts         DOM layers, panels, world-anchored labels
  data.ts            reads public/data/: catalog and tables
  data-types.ts      GENERATED by the data pipeline: one row interface per table
  debug.ts           ?debug view, anchor pick tool
  debug-math.ts      pure functions: debug outlines, pick result
  base.css           canvas and container layout
  overlay.css        overlay layers and panel slots
  exhibits/          the visualization; one file per exhibit
test/d3-clock.ts     fake clock helper for tests
test/fixtures/       small files tests read (a catalog and one table for data.ts)
e2e/                 Playwright smoke tests
scripts/
  validate-scene.ts  command-line check of a scene.json, using src/manifest.ts
  build-rad.sh       wraps Spark's build-lod
  assets-pull.mjs    downloads scene binaries listed in scripts/assets.json
  make-test-scene.mjs  writes the tiny test splat
```

There are no import rules beyond two. `exhibits/` use only what `ExhibitContext` gives them, plus D3
and three.js. `manifest.ts` imports nothing at runtime except valibot, because Node also runs it
directly for `validate-scene`.

### 4.2 State

`state.ts` holds one plain object, `AppState` (§13.2): phase, zone, focus, hover, selection, plate,
filters, mode. `state.set(patch)` shallow-merges and marks it changed. There are no actions,
reducers, selectors or subscriptions.

In any frame where the state changed, `frame()` calls each exhibit's `update(state, prev)` once.
That function re-runs the exhibit's D3 joins for scene nodes **and** charts. This is D3's general
update pattern, and it is what keeps 3D and 2D from drifting: both are redrawn from the same object
in the same call.

The player's pose is **not** in `AppState`; it changes every frame while walking and would re-run
every join. It lives in `nav.pose`. `nav` writes `zone` and `focus` into the state when they change.
An exhibit that must follow the camera continuously implements the optional `frame(dt)`.

### 4.3 The frame

```ts
// app.ts — the whole per-frame sequence
function frame(nowMs: number) {
  const dt = Math.min(nowMs - lastMs, 100) / 1000;
  lastMs = nowMs;

  nav.update(dt); // input → pose → camera; may set zone / focus
  pointer.update(); // pick; dispatch pointerenter / pointerleave

  let change = state.takeChange(); // null if nothing changed since last frame
  if (resized) {
    change = { state: state.get(), prev: null }; // prev = null tells exhibits to redraw everything
    resized = false;
  }
  if (change) for (const exhibit of exhibits) exhibit.update(change.state, change.prev);
  for (const exhibit of exhibits) exhibit.frame?.(dt);

  // Why: d3 ticks its transitions on its own schedule. Flushing here makes every transition,
  // on scene nodes and on SVG alike, current for this frame before we draw it.
  d3.timerFlush();
  renderer.render(scene, camera);
  overlay.update(camera); // move world-anchored labels

  rafId = requestAnimationFrame(frame);
}
```

`resized` is set by the container's `ResizeObserver`. An exhibit sees `prev === null` on its first
call and after every resize, and treats it as "redraw everything".

The loop stops on `visibilitychange` (hidden) and restarts on return.

### 4.4 Mounting into a container

```ts
mount(container: HTMLElement, options: MountOptions): Promise<App>
```

Nothing assumes the canvas fills the viewport.

- Size comes from a `ResizeObserver` on `container`; never from `window`.
- All layers (canvas, overlay, loading, errors) are absolutely positioned children of `container`.
  Nothing uses `position: fixed`.
- **Input only while the canvas has focus.** The canvas has `tabindex="0"`. Key listeners are on
  the canvas, not `window`. The wheel handler calls `preventDefault()` only when the canvas is the
  active element; otherwise the page scrolls. `touch-action: none` is applied only while focused.
  Clicking or tapping the canvas focuses it; Esc or a click outside releases it.
- `options.autofocus` (for the full-viewport case) focuses the canvas after the "enter" button.
- Only `main.ts` reads `location`. `mount` takes plain options, so two instances on one page work.

### 4.5 Not built

Router, i18n, undo, persistence, deep links, plugin or registry systems, quality tiers, sound. Sound
would be one more exhibit-like module reacting to state, unlocked by the existing "enter" click.

---

## 5. Scene description

### 5.1 World frame

Right-handed, **+Y up, metres, serving-level floor at y = 0**, origin at the centre of the walkable
floor's bounding box, +X along the main serving line. This is three.js's native frame; nothing is
flipped at load.

- Yaw: radians about +Y; 0 looks along −Z; positive turns left. Pitch: positive looks up, ±60°.
- A 2D point `[x, z]` is a position on the floor.
- **Anchor frame:** `position` is the attach point. Local **+Y is the surface normal**, **+Z points
  toward the diner**, **+X is the diner's right**.

### 5.2 `scene.json`

Types in §13.1, which are the definition. `manifest.ts` validates with a valibot schema whose output
must be assignable to those types; `parseManifest` returns the parsed value as `SceneManifest`, so
the compiler checks it. URLs resolve against `assetBase` if present, else the manifest's URL.

Check a manifest from the command line with **`pnpm validate-scene <path/to/scene.json>`** (exit 0
and one summary line if valid; exit 1 and the offending path if not). It runs
`node scripts/validate-scene.ts`, which calls the same `parseManifest` the app uses and also checks
that asset files referenced by relative URL exist on disk when there is no `assetBase`.

```jsonc
{
  "version": 1,
  "id": "arrillaga",
  "assetBase": "https://assets.example.org/scenes/arrillaga/v1/",
  "splats": [
    { "id": "serving", "url": "splats/serving.rad", "paged": true },
    { "id": "seating", "url": "splats/seating.rad", "paged": true }
  ],
  "splatRender": { "antialiased": true, "maxSh": { "desktop": 2, "phone": 0 } },
  "cutouts": [
    { "id": "S03-warmer", "shape": "box", "position": [4.2, 0.6, -2.5],
      "quaternion": [0, 0, 0, 1], "size": [1.8, 1.2, 0.9] }
  ],
  "models": [
    { "id": "warmer", "url": "meshes/warmer.glb" },
    { "id": "calibration", "url": "meshes/calibration.glb", "debug": true }
  ],
  "anchors": [
    { "id": "S03-W2", "type": "tray_well", "station": "S03", "label": "Grill, well 2",
      "position": [4.212, 0.915, -2.48], "quaternion": [0, 0, 0, 1],
      "surface": { "width": 0.53, "depth": 0.325 } },
    { "id": "S03", "type": "station", "label": "Grill",
      "position": [4.2, 0.9, -2.5], "quaternion": [0, 0, 0, 1], "trigger": { "radius": 2.0 } }
  ],
  "views": [ { "id": "entrance", "pose": { "x": 0, "z": 6, "yaw": 0, "pitch": 0 } } ],
  "nav": {
    "eyeHeight": 1.6, "radius": 0.3,
    "walkable": [ [[-25, -17], [25, -17], [25, 17], [-25, 17]] ],
    "obstacles": [ [[3.2, -3], [5.2, -3], [5.2, -2], [3.2, -2]] ],
    "spawn": { "x": 0, "z": 6, "yaw": 0, "pitch": 0 },
    "proxy": "meshes/collision.glb"
  },
  "capture": { "note": "free-form provenance; not interpreted" }
}
```

How the pieces enter the scene:

- **Splats and cutouts** are Spark objects added to the three.js scene by `scene-loader.ts`. They
  are not scene nodes. `scene.setCutout(id, enabled)` toggles one.
- **Anchors become scene nodes with a D3 join**, in `app.ts`:
  `ctx.scene.selectAll("group.anchor").data(manifest.anchors, d => d.id).join("group")` with
  `id` = the anchor id, `class` = `"anchor <type>"`, and position and quaternion set. So
  `ctx.scene.select("#S03-W2")` is that anchor, `ctx.scene.selectAll(".tray_well")` is every tray
  well, and each carries its `Anchor` record as its datum.
- **Models** are loaded once (`GLTFLoader` plus the meshopt decoder) and kept by id. They appear
  only where an exhibit appends a `model` node. `debug: true` models load only with `?debug`. Draco
  and KTX2 are not wired up.

### 5.3 Three scenes, one code path

| Scene | Where | Purpose |
|---|---|---|
| `test` | `public/scenes/test/`, committed, under 200 KB | A generated few-thousand-splat `.ply`, three placeholder anchors, a rectangular walkable area. For smoke tests and offline work. |
| `dev` | `public/scenes/dev/scene.json` committed; binaries pulled by `pnpm assets:pull`, git-ignored | Public sample `https://sparkjs.dev/assets/splats/fireplace.spz` (301k splats). Its entry has `transform.quaternion: [1,0,0,0]` because it is in OpenCV convention. Licence not stated: development only. |
| `arrillaga` | `public/scenes/arrillaga/scene.json` committed; binaries on R2 | The real scan. |

Swapping the manifest is the whole drop-in. The app also runs with `splats: []`, so the capture
lane's mesh-based fallbacks are manifest changes only.

---

## 6. Navigation and interaction

| Input (canvas focused) | Action |
|---|---|
| W / ↑, S / ↓ | Walk, 1.6 m/s |
| ← / → | Turn, 1.8 rad/s |
| A / D | Strafe |
| Mouse drag | Look, 0.003 rad per CSS px |
| Wheel | Walk along the heading |
| Click without drag | `click` on the scene node under the pointer |
| Touch: one-finger drag | Horizontal turns, vertical walks, from the touch-down point; 12 px dead zone |
| Touch: tap | `click` |
| Esc | Release focus |

No pointer lock: overlays need a cursor, and the inspiration piece ships without it too. Any
movement input cancels a guided move.

**Collision** is 2D. A position is valid if it is inside a `nav.walkable` polygon, outside every
`nav.obstacles` polygon, and at least `nav.radius` from every edge. On an invalid move, slide along
the blocking edge; if that fails, stay. The test is linear in the number of edges; a whole hall with
a few hundred obstacle edges costs microseconds per frame. Stairs and ramps are not supported.
Rejected: mesh collision with `three-mesh-bvh` (a dependency and a harder problem for one flat
floor).

**Zone:** the anchor with a `trigger` whose radius contains the player, nearest first; leaving needs
distance > `radius × 1.15`. **Focus:** among anchors with a `surface` or `trigger`, within 4 m and
20° of the view direction, the best aligned; else `null`. Both are pure functions in `nav-math.ts`.

**Guided moves:** `nav.flyTo(viewId | pose, ms)` is a `d3-transition` on the `nav` object that
interpolates x, z, yaw (shortest arc) and pitch. It sets `mode: "guided"` and back. Under reduced
motion it is a cut. It moves in a straight line; author views that can see each other.

Not built: pointer lock, gamepad, click-to-walk, minimap, joystick widget, path planning.

---

## 7. Overlay

```html
<div class="container">             <!-- whatever element mount() was given -->
  <canvas tabindex="0"></canvas>
  <div class="ov-world"></div>      <!-- world-anchored labels -->
  <div class="ov-ui"></div>         <!-- CSS grid: top / left / right / bottom panels -->
  <div class="ov-modal"></div>      <!-- loading, enter button, errors -->
</div>
```

- `overlay.panel(slot)` returns the panel element for a slot. An exhibit draws into it with ordinary
  D3 (`d3.select(panel).append("svg")…`). There is no chart base class or wrapper.
- `overlay.label(el, at)` anchors an HTML element to a world position. Each frame the overlay
  projects `at()` and writes `style.transform`; behind the camera or past 12 m it is hidden. Nothing
  reads layout inside the frame loop.
- Overlay containers have `pointer-events: none`; panels and labels opt back in.
- Responsive layout is CSS on the container's size (container queries): on a narrow container the
  side panels become a bottom sheet. When the container resizes, every exhibit's `update()` is
  called with `prev = null`, so it redraws at the new size.
- Each chart supplies a text description for screen readers.

Not built: label occlusion by the scan (needs depth readback), leader lines (add as an SVG line per
label if a design wants them), text rendered in 3D.

---

## 8. Data delivery (web side only)

`docs/data-pipeline.md` owns everything that lands in `public/data/`; its §8 is the contract. **Only
the pipeline writes there** (`uv run pipeline/build.py`). This section fixes how the browser reads
it.

- **Format: JSON files, nothing else.** The whole dish dictionary plus occurrences measured about
  200 KB gzipped and a slim row-level table 1.6 MB. No Parquet, Arrow or DuckDB-WASM in the browser.
- **`public/data/catalog.json`** (type `Catalog`, §13.4, mirroring data-pipeline.md §8.2): the
  snapshot id, per-source credits, annotation files, and for every table its file, hash, grain,
  scope, shape, row count and columns. Each column has a type, nullability, a description and one
  **provenance** class: `observed`, `derived`, `inferred` or `annotated`. This is how the site
  states exactly which fields are observed, and where its credit lines come from.
- **`public/data/<table>.json`** in one of two shapes, named in the catalog: `rows`
  (`[{col: value, …}, …]`) or `columns` (`{col: [values…], …}`).
- **Loading** (`src/data.ts`): `createData(baseUrl)` returns `{ catalog(), table(name) }`.
  `table(name)` reads the table's entry in the catalog, fetches the file once, and **always returns
  an array of row objects**: a `columns`-shaped file is zipped into rows on load, so exhibit code
  never sees the difference. Results are cached. The base URL and the fetch function are parameters,
  so the loader is tested in Node against a small fixture under `test/fixtures/data/`.
- **`src/data-types.ts`** is written by the pipeline's export step in the same run as the JSON, so
  types and files cannot drift. It is never edited by hand and is excluded from Biome. Format:

  ```ts
  // GENERATED by `uv run pipeline/build.py`. Do not edit by hand.
  // Snapshot <snapshot.id>

  /** <grain>. Scope: <scope>. */
  export interface CoverageByMonthRow {
    /** <description> [<provenance>] */
    month: string;
    n_services: number;
    note: string | null;
  }

  /** Table name → row type. */
  export interface Tables {
    coverage_by_month: CoverageByMonthRow;
    listing_eras: ListingErasRow;
  }
  ```

  Rules: one interface per table, named as the table name in PascalCase plus `Row`; tables in name
  order; fields in the catalog's column order; the type is the catalog `type` (`string`, `number`,
  `boolean`, `string[]`) with `| null` when `nullable`; then the `Tables` map. With it,
  `ctx.data.table("coverage_by_month")` is typed as `CoverageByMonthRow[]` and a misspelt table name
  is a compile error.
- Tables needed for the first view are awaited before `phase: "ready"`. Budget: at most 1 MB gzipped
  before the first view.

Until the pipeline's first export, `src/data-types.ts` is an empty placeholder and `public/data/`
does not exist. The placeholder exhibit uses rows it generates itself.

---

## 9. Loading, budgets and failure modes

| Budget | Target |
|---|---|
| JavaScript, gzip | ≤ 1.5 MB (three + Spark measured at 1.09 MB) |
| Data before the first view, gzip | ≤ 1 MB |
| Scene files on R2 | ≤ 150 MB total; streamed, never needed in full |
| Transferred before the first interactive view | ≤ 15 MB **[unverified]**; measure on the pilot scan |
| Frame rate | 60 fps on an M1-class laptop; 30 fps on a recent iPhone |
| Scene nodes on screen | ≤ 1,500 (§3.7) |

These are checked by hand with `?debug`, not by tests.

- **Loading:** `index.html` (and any host page) can show static "loading" markup inside the
  container before scripts run. `phase` becomes `"ready"` when the manifest has parsed, models have
  loaded, every `SplatMesh.initialized` has resolved and first-view tables have arrived. An "enter"
  button then starts the experience.
- **WebGL context lost:** stop the loop and show a message with a "Reload" button. Nothing is
  restored.
- **No WebGL2:** `main.ts` tests `getContext("webgl2")` first and shows a static panel. It is text
  only for now; the poster image and the link to the video are added when those exist. There is no
  2D-only version.
- **Reduced motion:** §3.6.
- **Mobile** means recent iPhones: touch navigation (§6), the responsive overlay (§7), Spark's iOS
  budget. Nothing broader is promised or tested.

---

## 10. Tooling and hosting

| Item | Choice |
|---|---|
| Package manager, runtime | pnpm 10, Node 24 |
| Runtime dependencies (exact pins) | `three@0.186.1`, `@sparkjsdev/spark@2.4.0`, `d3@7.9.2`, `valibot@1.5.0` |
| Dev dependencies (exact pins) | `typescript@7.0.2`, `vite@8.3.7`, `vitest@5.1.0`, `@playwright/test@1.65.0`, `@biomejs/biome@2.6.6`, `@types/three@0.186.0`, `@types/d3@7.4.3`, `@types/node@24.19.2`, `wrangler@4.160.0` |
| Vite | `base: "./"`, no plugins; shaders imported with `?raw` |
| TypeScript | `strict`, `noUncheckedIndexedAccess`, `verbatimModuleSyntax`, `erasableSyntaxOnly`, `allowImportingTsExtensions`, `moduleResolution: "bundler"`, `skipLibCheck`. The last-but-two let Node 24 run `scripts/*.ts` directly, with no build step. |
| Lint and format | Biome only |
| One command | `pnpm check` = Biome, `tsc --noEmit`, Vitest, `vite build`. Builders run it before every commit. |
| Other scripts | `pnpm dev`, `pnpm build`, `pnpm preview`, `pnpm test`, `pnpm e2e`, `pnpm format`, `pnpm assets:pull`, `pnpm validate-scene <scene.json>`, `pnpm deploy` |

All versions were read from the npm registry on 2026-11-10. Lanes do not edit `package.json`.

`valibot` exists for one job, validating `scene.json`, where a hand-written validator would be the
longest and least readable file in the project.

**Version control:** commits stay local. No pushes, no pull requests, no CI. `pnpm check` and the
smoke tests are run by hand.

**Hosting:**

- **Site:** Cloudflare Pages by direct upload: `pnpm build && wrangler pages deploy dist`. The
  repository stays private; nothing connects it to Cloudflare. Pages limits files to 25 MiB, which
  the site never approaches.
- **Scene binaries:** a Cloudflare R2 bucket, under versioned paths
  (`scenes/arrillaga/v3/…`) that are never overwritten. `scene.json` points there through
  `assetBase`. R2 serves range requests, which paged `.rad` needs. The bucket needs a CORS rule
  allowing `GET` and `HEAD` with the `Range` header from the site's origin. **[unverified]**:
  whether the public `r2.dev` URL is adequate for a class-sized audience; a custom domain avoids the
  question.
- `pnpm assets:pull` downloads the files listed in `scripts/assets.json` (`url`, `path`, `sha256`)
  into `public/scenes/`, so local work does not depend on the bucket.

**Building a `.rad`:** `scripts/build-rad.sh <input.ply|.spz> [build-lod flags]` writes
`<input>-lod.rad` next to the input. It runs Spark's `build-lod --quality`, adding `--max-sh=2`
unless a `--max-sh` flag is given; other flags (for example `--cluster-sh`) pass straight through.
It needs Rust, and a Spark checkout at tag v2.4.0: the folder named by `SPARK_SRC`, or else one it
clones into `~/.cache/cs448b-final-project/` on first use.

---

## 11. Testing

No assertion depends on wall-clock time or machine load. No test restates the implementation.

**Unit tests (Vitest, Node, no DOM library, no GPU):**

| File | What is asserted |
|---|---|
| `scene-dom` | The spike's suite, made permanent: keyed join with enter, update, exit and reorder; `insert`, `raise`, `lower`, `sort`; selectors; `classed`; each attribute writes the expected three.js property and reads back as a string; every unsupported call throws its named error |
| `scene-dom` transitions | With the fake clock: numbers reach `setAttribute` as numbers; values at chosen times; colour and `"x,y,z"` interpolation; interruption continues from the on-screen value; `exit.transition().remove()` removes the object from its parent; a transition on a plain object |
| `scene-events` | Enter and leave fire on exactly the nodes entered and left; `click` bubbles; a proxy hit in front suppresses the pick |
| `reduced-motion` | With the flag on, a transition with a delay and duration finishes on the next flush, including one that never set a duration |
| `state` | `set` merges; `takeChange` returns once per change and `null` otherwise; setting equal values is not a change |
| `nav-math` | Collision (inside, wall slide, corner, obstacle, radius); zone hysteresis; focus cone; shortest yaw arc |
| `manifest` | The three committed manifests parse; each kind of invalid manifest names the offending path |
| `data` | Against a fixture catalog: a `rows` table and a `columns` table both come back as row objects; each file is fetched once; an unlisted table name rejects |

**Browser smoke tests (Playwright, `scene=test`, `page.clock` installed before load):**

1. Reaches `phase: "ready"`; a known box pixel has its colour; a splat pixel differs from the clear
   colour (`expect.poll`, because Spark sorts in a worker).
2. A real mouse click at the projected position of a known box sets `state.selection`.
3. With ↑ held, `clock.runFor(1000)` moves the pose forward and sets `state.zone`.
4. With `getContext` stubbed to return `null`, the fallback panel is visible.

`window.__app` (`state`, `nav`, a `project` helper, and `pixelAt`, the colour drawn at a world
point) exists only when `mount` is given `{ test: true }`. `nav` is null until the scene has loaded.

The tests need the full Chromium build (`channel: "chromium"`; install with
`pnpm exec playwright install chromium`): Playwright's default headless shell renders WebGL in
software, where a splat scene never finishes drawing. A machine with no GPU falls back to software
rendering too, so these tests are run locally, not in CI. Two Playwright projects: `smoke` runs
against the production build, `dev` (the renderer harness and the two-instances-on-one-page test,
pages the production build does not contain) against the dev server.

**Deliberately not tested:** screenshots, frame rate, Spark's internals, how any chart looks, real
phones and the real scan (a manual checklist before each review).

---

## 12. Build plan

### 12.0 Step 0: skeleton commit (lead, strongest model)

Tooling files with every pin; `src/types.ts` exactly as §13; `src/state.ts` implemented with its
test; `test/d3-clock.ts` with a test; a stub for every other file in §4.1 exporting the §13.5
signatures and throwing `"not implemented"`; `src/app.ts` with `mount()` wired and `frame()` as
written in §4.3; the `test` scene manifest with `splats: []`; `scripts/validate-scene.ts` and
`scripts/build-rad.sh` in working form; `README.md`. After this commit a lane changes only its own
files, and nobody but the lead edits `package.json`, the config files, `README.md` or
`src/types.ts`.

### 12.1 Lanes

| Lane | Model | Owns |
|---|---|---|
| A. Renderer, loading, app shell | **Strongest** | `renderer.ts`, `scene-loader.ts`, `manifest.ts`, `app.ts`, `main.ts`, `index.html`, `base.css`, `public/scenes/**`, `scripts/validate-scene.ts`, `scripts/assets-pull.mjs`, `scripts/assets.json`, `scripts/make-test-scene.mjs`, `e2e/**` |
| B. Scene DOM | **Strongest** | `scene-dom.ts`, `scene-events.ts`, `reduced-motion.ts`, and their tests |
| C. Navigation | Standard | `nav.ts`, `nav-math.ts` |
| D. Overlay and data loader | Standard | `overlay.ts`, `overlay.css`, `data.ts`, `test/fixtures/data/**` |
| E. Debug tools (starts when A can load a scene) | Standard | `debug.ts`, `scripts/build-rad.sh` |

B is small (two files of a few hundred lines) but it is the piece everything else is read through,
and its correctness depends on details of D3's internals; give it the strongest model and the spike
code as a starting point. A integrates a young library and owns the failure modes.

**Lane A.** `mount` per §4.4; renderer per §2.4; manifest validation; loading splats, cutouts,
models and proxy with progress; the anchor join of §5.2; context-loss and no-WebGL2 panels; the
generated test splat; the four smoke tests.
Acceptance: `scene=test` and `scene=dev` reach `ready`; `pnpm validate-scene` exits 0 on the three
committed manifests and 1, naming the path, on a broken one; toggling a cutout changes a probed
pixel;
the app works in a 600 × 400 container on a scrolling page without capturing scroll or keys until
clicked; two instances on one page both run.
Out of scope: tiers, state restore, on-demand rendering, environment maps.

**Lane B.** `SceneNode` and `SceneDocument` per §3.2–3.4; picking and events per §3.5; the
reduced-motion patch.
Acceptance: the §11 unit tests for its three files; §3.9 type-checks unchanged apart from supplying
`makePlaceholderRows`; `scene-dom.ts` stays under about 400 lines and carries the "why" comments
listed in §1.
Out of scope: instancing (§3.8), text nodes, per-node custom shader attributes beyond `u-*`.

**Lane C.** §6. Pure functions first, with tests; then the input layer; then `flyTo`.
Acceptance: the `nav-math` tests; keys do nothing until the canvas is focused; input cancels a
guided move.
Order if time is short: keyboard and drag, then touch, then `flyTo`, then focus.

**Lane D.** §7 and §8's loader. Lane D writes nothing under `public/data/`; only the pipeline does.
Acceptance: a panel in each slot lays out at 1440 × 900 and at 390 × 844; a label follows its world
point and hides behind the camera; against a fixture catalog with one `rows` table and one
`columns` table under `test/fixtures/data/`, `table()` returns the same typed row objects for both,
fetches each file once, and rejects with the table name for a table the catalog does not list.

**Lane E.** `?debug`: anchor axes and surface outlines, cutout boxes, walkable and obstacle
outlines, proxy wireframe, `debug` models, pose and frame-time readout; and the **anchor pick
tool** (click → raycast the proxy or a `debug` model → copy `{ position, normal }` JSON). Lane E
also maintains `scripts/build-rad.sh` (§10), which Step 0 ships in working form.
Acceptance: in the test scene every anchor and polygon is drawn where the manifest says; a click on
the floor copies a position within 1 cm.
Out of scope: an editor UI.

### 12.2 Integration (lead, target Nov 16)

`src/exhibits/placeholder.ts` is §3.9. Done when bars stand on a placeholder anchor, a filter change
animates enter, update and exit, hovering a 3D bar highlights the SVG bar and the reverse, and
walking into a trigger changes a panel.

### 12.3 What slips first

Focus, `flyTo`, world-anchored labels, the frame-time readout. Not negotiable: the scene DOM, the
frame loop, manifest loading with cutouts, keyboard and touch navigation, the anchor pick tool.

---

## 13. Shared types (verbatim; `src/types.ts`)

### 13.1 Scene manifest

```ts
export type Vec2 = readonly [number, number];
export type Vec3 = readonly [number, number, number];
/** x, y, z, w */
export type Quat = readonly [number, number, number, number];

export interface Pose {
  /** World metres on the floor plane. */
  x: number;
  z: number;
  /** Radians about +Y. 0 looks along -Z; positive turns left. */
  yaw: number;
  /** Radians. Positive looks up. Clamped to ±60°. */
  pitch: number;
}

export interface Transform {
  position: Vec3;
  quaternion: Quat;
  scale: number;
}

export interface SceneManifest {
  version: 1;
  id: string;
  /** If present, asset URLs resolve against this instead of the manifest URL. */
  assetBase?: string;
  /** May be empty. */
  splats: SplatAsset[];
  splatRender: {
    antialiased: boolean;
    maxSh: { desktop: 0 | 1 | 2 | 3; phone: 0 | 1 | 2 | 3 };
  };
  cutouts: Cutout[];
  models: ModelAsset[];
  anchors: Anchor[];
  views: View[];
  nav: NavSpec;
  /** Capture provenance. Not interpreted. */
  capture?: Record<string, unknown>;
}

export interface SplatAsset {
  id: string;
  /** .rad when `paged`; otherwise .spz, .ply or .sog. */
  url: string;
  /** true only for a .rad built by Spark's build-lod. */
  paged: boolean;
  /** Default identity. The real scan omits it: the frame is baked into the file. */
  transform?: Transform;
}

export interface Cutout {
  id: string;
  shape: "box" | "sphere";
  /** Centre, world metres. */
  position: Vec3;
  quaternion: Quat;
  /** Box: full extents along local x, y, z. Sphere: size[0] is the diameter. */
  size: Vec3;
  /** Metres. Default 0.02. */
  softEdge?: number;
  /** Default true. */
  enabled?: boolean;
}

export interface ModelAsset {
  /** Used by `<model src="id">`. */
  id: string;
  url: string;
  /** Load only with ?debug, and show it at the world origin. */
  debug?: boolean;
}

export interface Anchor {
  /** Stable id shared with the data, e.g. "S03-W2". Becomes the scene node's id. */
  id: string;
  /** Open set: "tray_well", "station", "screen", ... Becomes a class on the scene node. */
  type: string;
  station?: string;
  label?: string;
  /** Attach point, world metres. */
  position: Vec3;
  /** Local +Y = surface normal, +Z = toward the diner, +X = the diner's right. */
  quaternion: Quat;
  /** Usable extent along local X (width) and local Z (depth), centred on `position`. */
  surface?: { width: number; depth: number };
  /** Presence inside this radius (metres, on the floor) sets AppState.zone. */
  trigger?: { radius: number };
  /** Not interpreted. */
  meta?: Record<string, unknown>;
}

export interface View {
  id: string;
  label?: string;
  pose: Pose;
}

export interface NavSpec {
  eyeHeight: number;
  /** Player collision radius, metres. */
  radius: number;
  /** Outer boundaries as [x, z] lists. */
  walkable: Vec2[][];
  /** Holes as [x, z] lists. */
  obstacles: Vec2[][];
  spawn: Pose;
  /** collision.glb: pick occlusion and debug picking. Never rendered outside ?debug. */
  proxy?: string;
}
```

### 13.2 State

```ts
export interface MarkRef {
  /** A name the exhibit chooses, so keys from different exhibits cannot collide. */
  layer: string;
  key: string;
}
export interface PlateItem {
  key: string;
  qty: number;
}
export type FilterValue =
  | string
  | number
  | boolean
  | null
  | readonly string[]
  | readonly [number, number];

export interface AppState {
  phase: "loading" | "ready" | "error";
  mode: "free" | "guided";
  /** Anchor id whose trigger contains the player. */
  zone: string | null;
  /** Anchor id the player is looking at. */
  focus: string | null;
  hover: MarkRef | null;
  selection: MarkRef | null;
  plate: readonly PlateItem[];
  /** Replace the object to change a filter; exhibits compare it by identity. */
  filters: Readonly<Record<string, FilterValue>>;
}

export interface State {
  get(): AppState;
  /** Shallow merge. Setting values identical to the current ones is not a change. */
  set(patch: Partial<AppState>): void;
  /** For app.ts only: the change since the last call, or null. */
  takeChange(): { state: AppState; prev: AppState | null } | null;
}
```

Adding a state field is adding it to `AppState` and to the initial object in `state.ts`.

### 13.3 Scene DOM

```ts
import type * as d3 from "d3";
import type { Object3D } from "three";
import type { Tables } from "./data-types";

/**
 * A d3 selection of scene nodes. d3's typings only admit DOM elements, so scene-dom.ts creates this
 * with one cast and exhibits use it as an ordinary selection.
 */
export type SceneSelection = d3.Selection<Element, unknown, null, undefined>;

/** What code outside scene-dom.ts may rely on. The members D3 itself needs are listed in §3.2. */
export interface SceneNode {
  readonly tagName: string;
  /** The three.js object this node owns. Do not touch it on primitives (§3.8). */
  readonly object: Object3D;
  readonly parentNode: SceneNode | null;
  getAttribute(name: string): string | null;
  setAttribute(name: string, value: unknown): void;
  dispatchEvent(event: SceneEvent): boolean;
}

export interface SceneEvent {
  readonly type: "click" | "pointerenter" | "pointerleave" | (string & {});
  target: SceneNode | null;
  currentTarget: SceneNode | null;
  /** World-space hit position, for pointer events. */
  point?: Vec3;
  /** The DOM event that caused this one; d3.pointer(event) reads it. */
  sourceEvent?: Event;
  stopPropagation(): void;
}
```

### 13.4 Exhibits, overlay, data

```ts
export type Slot = "top" | "left" | "right" | "bottom";

export interface Overlay {
  /** The panel element for a slot. Draw into it with D3. */
  panel(slot: Slot): HTMLElement;
  /** Anchor an HTML element to a world position (null hides it). Returns a remove function. */
  label(el: HTMLElement, at: () => Vec3 | null): () => void;
}

export interface Nav {
  /** Current pose. Read it; do not write it. */
  readonly pose: Readonly<Pose>;
  /** Animated move to a view id or a pose. A cut under reduced motion. */
  flyTo(target: string | Pose, ms?: number): void;
}

export interface ExhibitContext {
  /** d3.select(root scene node). Anchors are its child groups: scene.select("#<anchor id>"). */
  scene: SceneSelection;
  manifest: SceneManifest;
  state: State;
  overlay: Overlay;
  nav: Nav;
  data: Data;
  setCutout(id: string, enabled: boolean): void;
}

export interface Exhibit {
  /**
   * Re-run the D3 joins. Called in every frame where state changed, with the previous state.
   * `prev` is null on the first call and after the container resizes: redraw everything.
   */
  update(state: AppState, prev: AppState | null): void;
  /** Optional: runs every frame, for things that follow the camera. */
  frame?(dtSeconds: number): void;
}
/** An exhibit file exports one of these. Build nodes and chart skeletons here; return the hooks. */
export type ExhibitFactory = (ctx: ExhibitContext) => Exhibit | Promise<Exhibit>;

export type Provenance = "observed" | "derived" | "inferred" | "annotated";

/** public/data/catalog.json. Mirrors docs/data-pipeline.md §8.2; change both together. */
export interface Catalog {
  catalog_version: 1;
  snapshot: {
    /** What the site prints to say which data it shows. */
    id: string;
    inputs_sha256: string;
    reference_sha256: string;
    sources: CatalogSource[];
    annotations: CatalogAnnotation[];
    unified: {
      offerings: number;
      services: number;
      dishes: number;
      first_date: string;
      last_date: string;
      defects_applied: Record<string, number>;
    };
  };
  /** One sentence per class, for display. */
  provenance_classes: Record<Provenance, string>;
  tables: Record<string, CatalogTable>;
}

export interface CatalogSource {
  source: string;
  tier: number;
  kind: string;
  priority: number;
  files: number;
  bytes: number;
  first_date: string;
  last_date: string;
  rows_ingested: number;
  rows_in_unified: number;
  /** Credit link text and target. */
  name: string;
  author: string | null;
  url: string | null;
  /** The full credit sentence, for plain-text contexts. */
  attribution: string;
}

export interface CatalogAnnotation {
  variable: string;
  files: { file: string; sha256: string; rows: number }[];
  class: Provenance;
  method_share_of_offerings: Record<string, number>;
  attribution: string;
}

export interface CatalogTable {
  file: string;
  sha256: string;
  bytes: number;
  grain: string;
  scope: string;
  /** rows: [{col: value}, …]. columns: {col: [values…]}. data.table() returns rows either way. */
  shape: "rows" | "columns";
  row_count: number;
  first_date: string | null;
  last_date: string | null;
  columns: CatalogColumn[];
}

export interface CatalogColumn {
  name: string;
  type: "string" | "number" | "boolean" | "string[]";
  nullable: boolean;
  provenance: Provenance;
  description: string;
}

/** Reads public/data/. `T` maps table names to row types; the app uses the generated `Tables`. */
export interface Data<T = Tables> {
  catalog(): Promise<Catalog>;
  /** Fetches once and caches. Always returns row objects, whatever the table's shape on disk. */
  table<K extends keyof T & string>(name: K): Promise<T[K][]>;
}

export interface MountOptions {
  sceneUrl: string;
  exhibits: ExhibitFactory[];
  /** Focus the canvas after "enter". Use when the container fills the viewport. */
  autofocus?: boolean;
  debug?: boolean;
  /** Expose window.__app for smoke tests. */
  test?: boolean;
}
export interface App {
  state: State;
  nav: Nav;
  dispose(): void;
}
```

### 13.5 Function signatures (one per file)

```ts
// app.ts
export function mount(container: HTMLElement, options: MountOptions): Promise<App>;
// state.ts
export function initialState(): AppState;
export function createState(initial: AppState): State;
// scene-dom.ts
export function createSceneDocument(rootObject: Object3D, models: Map<string, Object3D>):
  { root: SceneNode; scene: SceneSelection };
// scene-events.ts
export function createScenePointer(canvas: HTMLCanvasElement, camera: Camera, root: SceneNode,
  proxy: Object3D | null): { update(): void; dispose(): void };
// reduced-motion.ts
export function installReducedMotion(isReduced: () => boolean): void;
// renderer.ts
export function createRenderer(canvas: HTMLCanvasElement):
  { renderer: WebGLRenderer; scene: Scene; camera: PerspectiveCamera;
    resize(width: number, height: number): void };
// scene-loader.ts
export function loadScene(manifestUrl: string, scene: Scene, onProgress: (stage: string) => void):
  Promise<{ manifest: SceneManifest; models: Map<string, Object3D>; proxy: Object3D | null;
            setCutout(id: string, enabled: boolean): void }>;
// manifest.ts
export function parseManifest(json: unknown, manifestUrl: string): SceneManifest;
// nav.ts
export function createNav(canvas: HTMLCanvasElement, camera: PerspectiveCamera,
  manifest: SceneManifest, state: State): Nav & { update(dtSeconds: number): void; dispose(): void };
// overlay.ts
export function createOverlay(container: HTMLElement):
  Overlay & { update(camera: Camera): void; dispose(): void };
// data.ts
export function createData<T = Tables>(baseUrl: string,
  fetchJson?: (url: string) => Promise<unknown>): Data<T>;
// debug.ts
// Returns an Exhibit, so the frame loop keeps its readout current with no special case. It has a
// scene DOM of its own, so the app's hover and click picking never sees a debug mark.
export function installDebug(app: { scene: Scene; camera: Camera; canvas: HTMLCanvasElement;
  manifest: SceneManifest; proxy: Object3D | null; nav: Nav; overlay: Overlay }): Exhibit;
```

---

## 14. Requirements and questions for the capture lane

§13.1 is the single manifest and anchor contract.

### 14.1 Deliverables

| File | Requirement |
|---|---|
| `scene.json` | Conforms to §13.1: anchors, cutouts, views and nav polygons inline; pipeline metadata under `capture`. Check it with `pnpm validate-scene <path/to/scene.json>` (§5.2). |
| `splats/*.rad` | Built with `scripts/build-rad.sh <master.ply>` (§10), which runs Spark `build-lod` at tag v2.4.0 with `--quality --max-sh=2`. In the world frame; no `transform`. One file is ideal; **2–3 files (serving, seating north, seating south) are fine**, up to about 6. **Total at most 150 MB.** All trained with anti-aliasing. |
| `meshes/collision.glb` | Hand-authored boxes, at most 5k triangles. Pick occlusion and anchor picking. Need not be watertight. |
| `meshes/<model>.glb` | Replacement models, authored in an anchor's local frame (§5.1), origin at the attach point. glTF 2.0, uncompressed or meshopt. |
| `meshes/calibration.glb`, `meshes/lidar_reference.glb` | `debug: true` models, in the world frame. Never shipped to users. |

### 14.2 Answers to the capture lane's questions

1. **Library and format.** Spark 2.4.0; `.rad` with `paged: true`. No SOG, no SPZ, no separate
   mobile files.
2. **Anti-aliasing.** Train with it. It is one renderer-wide setting, so one scene cannot mix
   anti-aliased and classic splats. Your fallback rule is confirmed: a scene built from Scaniverse
   or other non-AA output sets `antialiased: false` for everything. I have nothing better; Spark
   exposes no per-object switch **[docs]**. If a mix is ever unavoidable, set the flag for the
   content seen closest and judge by eye.
3. **SH degree.** SH2 on desktop, SH0 on phones through the runtime cap. See item 13 for
   `--cluster-sh`.
4. **Budgets.** Spark's draw budgets (2.5M desktop, 1.5M iOS) decide what is drawn. The files may
   hold 4–6M splats.
5. **Multiple splat objects.** Fine; they sort together **[spike]**.
6. **Runtime cutouts.** Yes **[spike]**. Your estimate of 20–40 is fine on a desktop: 40 boxes on
   2.9M splats held 60 fps **[spike]**. Phones are **[unverified]**; if they struggle, bake the
   cutouts that are never toggled with `splat-transform --filter-box` and keep runtime cutouts for
   the ones an exhibit reveals.
7. **Occluders.** None. Opaque meshes are already hidden by scanned surfaces, and a depth-only
   proxy cuts holes in the scan **[spike]**.
8. **Camera.** Eye height 1.6 m; vertical FOV 60° (75° portrait); pitch ±60°; confined to
   `nav.walkable` minus `nav.obstacles` with a 0.3 m radius. Keep the walkable polygon inside the
   well-captured envelope, as you propose. Table clusters as single obstacles are right; a few
   hundred obstacle edges cost nothing at runtime.
9. **Frame.** As you propose: origin at the centre of the walkable floor's bounding box.
10. **Anchor authoring.** A `?debug` click-to-pick tool (Lane E, about Nov 14). Blender empties
    remain fine.
11. **Loading.** LoD streaming, coarse to fine.
12. **Glass and translucent marks.** A cutout per scanned guard is enough; see §2.3.
13. **Total size and build flags (your §7.5 item 1).** Agreed: the total rises to **150 MB**. With
    paged loading the total costs storage, not time to first view; the first-view transfer is the
    number to watch, and the pilot should measure it (target 15 MB). Start with
    `--quality --max-sh=2` **without** `--cluster-sh`: on a real SH2 scan I measured 18 MB per
    million splats, well under your synthetic 39.5, so 150 MB may hold 5M or more as is. Add
    `--cluster-sh` only if the real scan does not fit. Spark does load and draw a clustered `.rad`
    correctly **[spike]**, but on my test file the clustering was lossless and saved 0.2% while
    taking 20 minutes instead of 3, so neither its saving nor its visual cost on real data is
    known. If clustering is needed and looks wrong, drop to `--max-sh=1`.
14. **Float precision.** Your reading matches mine: the file is float32, so only runtime packing can
    step. The renderer will run with `pagedExtSplats: true`; your +25 m pilot test decides whether
    it can be turned off to save GPU memory.
15. **Flat floor.** If night 1 finds steps or platforms, exclude them from `nav.walkable`. The
    renderer will not gain per-polygon floor heights in this project.

### 14.3 Remaining questions

1. On the pilot `.rad`: megabytes transferred before a stable first view, on a throttled
   connection.
2. Real megabytes per million splats at SH2 for this hall.
3. If clustering turns out to be needed: how much it saves on the real scan and whether the loss
   is visible.

---

## 15. Verification record and sources

Spike code (not part of the repository), all under
`/private/tmp/claude-501/-Users-zanestjohn-Documents-GitHub-cs448b-final-project/da940de4-c6f3-47e3-8390-aeabcdf2df4a/scratchpad/architecture/`:

- `d3spike/vdom.mjs`: prototype scene nodes (with an instanced backing, which the spec defers).
- `d3spike/surface.test.mjs`, `record.mjs`: the D3 suite and the recording Proxy behind §3.2.
- `d3spike/bench.mjs`, `color.mjs`: the D3 numbers in §3.7. `spike/meshes.js`: the three.js numbers.
- `d3spike/clock.html`, `clock.mjs`: `timerFlush` sync and Playwright clock behaviour.
- `d3spike/ts/example.ts`: §3.9 type-checked.
- `spike/main.js`, `scene.js`, `cut.js`, `cmp.mjs`: splat compositing, cutouts, cutout cost, and
  the clustered-versus-plain comparison.

Not verified by running: anything on a physical phone; Spark after a context restore; removing a
`SplatEdit`; `maxSh` on paged files; float16 stepping at hall scale; a lossy SH codebook's look;
first-view transfer size; R2 and Cloudflare Pages limits (from their published terms; confirm at
setup); the plain one-object-per-node `SceneNode` as specified (the prototype measured was the
instanced variant, so its D3-side numbers carry over and its three.js-side numbers were measured
separately with plain meshes).

Sources:

- Spark docs and source at v2.4.0: https://sparkjs.dev/docs/ , https://github.com/sparkjsdev/spark
- d3-selection 3.0.1, d3-transition 3.0.2, d3-timer 3.0.2 (the published bundles, read directly)
- GaussianSplats3D status: https://github.com/mkkellogg/GaussianSplats3D
- three.js `GaussianSplat`: https://threejs.org/docs/pages/GaussianSplat.html
- Spark Radix: https://radiancefields.com/spark-radix-brings-webgpu-splat-rendering-to-threejs
- Gaussian Splat Lite: https://discourse.threejs.org/t/gaussian-splat-lite-1-0-webgpu-streaming-lod-and-depth-rendering-for-three-js/94234
- npm registry (`npm view`, 2026-11-10) for every pinned version
- `docs/research/01-prior-art-and-project-spec.md`, `docs/research/02-3d-capture.md`, `eda/08_web_sizes.py`
