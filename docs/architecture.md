# Architecture spec: the medium

Status: 2026-11-10. Reconciled with `docs/research/02-3d-capture.md` (capture lane) in this pass.
Audience: builder agents working in parallel git worktrees. Follow the contracts in §12 verbatim.

This document designs the **medium**: an engine in which data-driven 3D elements and 2D charts can
be expressed and changed cheaply. It does not design the visualization. Every example is a
**placeholder**.

Schedule this spec is scoped to: design review Nov 30 / Dec 2, final due Dec 10, 2026 (about four
weeks). The foundation in §11 is sized to merge by **Nov 16**, leaving two weeks of visualization
work before the review.

Legend: **[spike]** = I ran it today (code in the scratch dir, §14). **[docs]** = read in the
library's docs or source, not run. **[unverified]** = a reasoned guess; check before relying on it.

---

## 0. Decisions at a glance

| # | Topic | Decision |
|---|---|---|
| 1 | Splat renderer | **Spark `@sparkjsdev/spark@2.4.0`** on `THREE.WebGLRenderer` (WebGL2). Fallback: three.js's own `GaussianSplat` addon (r186+, `WebGPURenderer` only). |
| 1 | three.js | **`three@0.186.1`**, `@types/three@0.186.0`. `0.187.0` passed the same spikes. |
| 1 | Scene delivery | One or a few **`.rad`** files (Spark LoD tree), loaded with `paged: true` (HTTP range streaming). No hand-made mobile files. |
| 1 | Removing scanned objects | **Runtime cutouts** (`SplatEdit` box/sphere), listed in the manifest. No pre-cut station files. |
| 1 | Occluder meshes | **Not used.** Opaque meshes are already hidden by scanned surfaces; depth-only occluders punch holes in the scan. Both **[spike]**. |
| 2 | D3 ↔ Three | D3's non-DOM modules plus a **purpose-built keyed join over `InstancedMesh`** (`Marks`). `d3-selection`/`d3-transition` are used for SVG/HTML only. This departs from the owner's stated preference; see §2. |
| 3 | App shape | **Custom class-based TypeScript engine**, no React. One store, one frame loop. |
| 4 | Scene description | One file, **`scene.json`**: splats, cutouts, models, anchors, views, nav polygons. Frame: right-handed, +Y up, metres, floor at y = 0. |
| 5 | Navigation | Keyboard + drag-look + wheel, **no pointer lock**. Touch: one-finger drag. 2D polygon collision. |
| 6 | Overlays | DOM layers over the canvas. Charts are small D3 units fed by store selectors. World-anchored elements move with `transform` only. |
| 7 | Data delivery | **Pre-shaped JSON** built by SQL files (DuckDB via `uv`), committed. No Parquet, Arrow or DuckDB-WASM in the browser. |
| 9 | Tooling | pnpm 10, Vite 8, TypeScript 7 (strict), Biome 2, Vitest 5, Playwright. Deploy: GitHub Pages; scene binaries on Cloudflare R2. |

---

## 1. Splat rendering

### 1.1 Choice: Spark 2.4.0

Spark is the only maintained option that (a) plugs into an ordinary three.js scene graph and
`WebGLRenderer`, (b) has LoD and range-request streaming, (c) can hide splats at runtime, and (d)
runs on phones. It is MIT, backed by World Labs, and had six releases between April and October 2026
(2.0.0 on 2026-04-14, 2.4.0 on 2026-10-20). It supports `.ply` (including compressed), `.spz`
(v1–v4), `.splat`, `.ksplat`, `.sog` and its own `.rad`. **[docs]**

A consequence to accept: Spark needs `WebGLRenderer`, so **custom shaders are GLSL**
(`ShaderMaterial`, `onBeforeCompile`), not TSL/WebGPU.

Rejected:

| Option | State on 2026-11-10 | Why not |
|---|---|---|
| mkkellogg/GaussianSplats3D 0.4.7 | Last npm release Jan 2025. Its README says it is no longer in active development and points to Spark. | Unmaintained. |
| three.js `GaussianSplat` addon (r186+) | In core; `WebGPURenderer` only (its `forceWebGL` backend works, `WebGLRenderer` does not). No LoD, no streaming, no editing. | Missing three things we need. It is the **fallback** because it is the only other path that keeps three.js. |
| Spark Radix 0.0.1 (`@sparkjsdev/radix`) | Experimental WebGPU renderer from the Spark team. No LoD, no SDF edits, no raycasting. | Experimental and missing the same features. |
| Gaussian Splat Lite 1.0 | New, one author, Apache-2.0. Has a depth pass and reads `.rad`. | Too young to bet a four-week project on. Worth a look only if Spark fails. |
| PlayCanvas engine 2.24 / SuperSplat | Excellent, maintained. | A different engine; discards three.js. Its tools (`splat-transform`, SuperSplat) are still used offline by the capture lane. |
| `@lumaai/luma-web` 0.2.2 | Peer-depends on three ^0.157; Luma captures only. | Stale and tied to one capture service. |

### 1.2 What the spikes showed

All runs: Spark 2.4.0, headless Chromium, Apple M1 Pro (ANGLE Metal). "Both" means three 0.186.1 and
0.187.0.

| Claim | Result |
|---|---|
| Opaque mesh in front of splats hides them | Pass, both. |
| **Opaque mesh behind a splat surface is hidden by it** | Pass, both. On a real 301k-splat scan, a mesh 0.6 m behind the surface left the pixel identical to the baseline. |
| Two `SplatMesh` objects sort against each other | Pass, both. |
| `SplatEdit` box/sphere with `MULTIPLY`, opacity 0 removes splats, and a mesh behind becomes visible | Pass, both; with on-load LoD, with a prebuilt `.rad`, and with `paged: true`. Works when added after the scene is running. |
| Blended transparent mesh (`transparent: true`) | **Order-dependent.** Correct only if it draws before the splats when it is behind them and after when in front. Forced before: it wrongly hides the splats behind it. Forced after: it wrongly shows through splats in front of it. |
| `alphaHash: true` mesh | Correct in both directions regardless of order (it is drawn in the opaque pass). Looks dithered. |
| Depth-only mesh (`colorWrite: false`) in front of a splat surface | **Punches a black hole**: splats behind it fail the depth test. |
| `build-lod` CLI | Built from source in 76 s (needs Rust). A 301k-splat `.spz` (4.4 MB) became a 6.2 MB `.rad` in 4 s. |
| Vite 8 dev server and production build with Spark | Pass, no special config. Bundle with three + Spark: 1.09 MB gzip. |
| Software WebGL (SwiftShader, as on CI) | The synthetic compositing scene passes. The 301k-splat scene is too slow to finish in 60 s. |
| `SplatMesh.raycast` | Works on `.spz` without LoD and on `.rad`. Returns nothing with on-load `lod: true`. Docs say it scans every splat on the CPU. |

Why the compositing works this way **[docs + spike]**: `SparkRenderer` is one `THREE.Mesh` with a
transparent material, `depthTest: true`, `depthWrite: false`. three.js draws all opaque objects
first, then transparent objects sorted by `renderOrder` and distance. So splats are tested against
opaque depth and blended over whatever is behind them, but never write depth themselves.

### 1.3 Compositing rules (builders must follow)

1. **Data marks and replacement models are opaque by default.** They composite correctly with the
   scan in both directions.
2. **Translucent marks**: pick one, per material.
   - `alphaHash: true` (keeps `transparent: false`). Correct everywhere, dithered look.
   - `transparent: true`, `depthWrite: false`, `renderOrder = RENDER_ORDER.afterSplats`. Smooth, but
     it draws over any splat in front of it. Use only where nothing scanned sits between the camera
     and the mark (for example, marks floating above a counter).
3. Never give a blended transparent mesh `depthWrite: true` in this scene.
4. Never render depth-only occluders.
5. Do not call `SplatMesh.raycast` at runtime. Picking uses marks and the collision proxy (§5.5).
6. `renderer.toneMapping = NoToneMapping`. Default mark material is `MeshBasicMaterial`, so a D3
   colour string appears on screen as that exact sRGB colour **[spike]**. Lit materials shift
   colour; use them for models, not for colour-encoded marks.

```ts
export const RENDER_ORDER = { splats: 0, afterSplats: 10 } as const;
```

### 1.4 Renderer settings

| Setting | Desktop | Mobile | Note |
|---|---|---|---|
| `WebGLRenderer` | `antialias: false`, `powerPreference: "high-performance"` | same | MSAA does nothing for splats and costs a lot. **[docs]** |
| Pixel ratio | `min(devicePixelRatio, 1.5)` | `min(devicePixelRatio, 1.5)` | Tunable constants in `engine/tiers.ts`. |
| LoD budget | Spark default (2.5M splats) | Spark default (1.5M iOS, 1M Android) | Scale with `lodSplatScale`, not by hand. **[docs]** |
| `maxPagedSplats` | 6,291,456 | 2,097,152 | Must be a multiple of 65,536. Default (16.7M) wastes GPU memory for a scene this size. |
| `pagedExtSplats` | `true` | `true` | Float32 centres. Spark's default float16 centres step by about 1.5 cm at 16–32 m from the origin. **[unverified]** that this is needed; check with `calibration.glb` and turn off if there is no visible difference. |
| Anti-aliasing mode | from `splatRender.antialiased` | same | `true` → `{ preBlurAmount: 0, blurAmount: 0.3 }` (Spark's default). `false` → `{ preBlurAmount: 0.3, blurAmount: 0 }`. One setting for the whole renderer. **[docs]** |
| SH degree | `splatRender.maxSh.desktop` | `splatRender.maxSh.mobile` | Set `splatMesh.maxSh`, then `updateGenerator()`. **[docs]** |
| Camera | Vertical FOV 60° (75° when the viewport is portrait), near 0.05 m, far 200 m | same | |

Loading: `.rad` → `new SplatMesh({ url, paged: true })`. Any other format (dev sample) →
`new SplatMesh({ url, lod: true })`. Await `splatMesh.initialized`.

Cutouts: one `SplatEdit({ rgbaBlendMode: MULTIPLY, softEdge, sdfSmooth: 0 })` per cutout, holding one
`SplatEditSdf({ type: BOX | SPHERE, opacity: 0 })`, added to the scene root (world space). For a
box, `sdf.scale` is the **half**-extents **[spike]**; for a sphere, set `radius`. Toggle a cutout by
adding or removing its `SplatEdit` from the scene (adding at runtime is **[spike]**, removing is
**[unverified]**).

### 1.5 Not built

- WebGPU path. Revisit only if Spark is abandoned.
- Environment maps from the scan (`spark.renderEnvMap`) for lighting models. A hemisphere light plus
  one directional light is the default.
- On-demand rendering (`onDirty`). The loop runs every frame while the tab is visible.
- Dynamic resolution scaling. Tiers are static, with URL overrides.

---

## 2. The D3 ↔ Three.js binding

### 2.1 Recommendation, and where it departs from the owner's preference

The owner asked for D3 to "bind to Three.js and control shapes, models, etc. as if they were DOM
elements". I recommend **not** running `d3-selection` over the scene graph. Instead:

- Use the D3 modules that have nothing to do with the DOM as they are: `d3-scale`,
  `d3-scale-chromatic`, `d3-array`, `d3-interpolate`, `d3-ease`, `d3-color`, `d3-shape`,
  `d3-format`, and `d3-hierarchy`/`d3-force` if a design needs them.
- Provide one small layer, **`Marks`**, that reproduces the part of `d3-selection` that matters in
  3D: a keyed data join with enter, update and exit; accessor functions `(d, i) => value`; and
  interruptible, eased transitions. It writes straight into `InstancedMesh` buffers.
- Use real `d3-selection`, `d3-transition` and `d3-axis` for everything that is SVG or HTML.

Reasons:

1. `d3-selection` is a DOM mutation API. Its transferable idea, the join, is about 60 lines, and we
   reproduce its semantics exactly (`core/join.ts`).
2. Making it work on three.js objects means either a detached tree of custom elements mirrored into
   the scene every frame, or fake nodes that implement the slice of the DOM D3 touches internally
   (`ownerDocument`, `querySelectorAll`, `insertBefore`, `getAttribute`…). Both give one object per
   mark, which rules out instancing for thousands of marks. Both pass attribute values through
   strings inside `d3-transition`.
3. `d3-transition` runs on `d3-timer`, a global clock that cannot be injected. We need one clock
   that tests can step by hand (§10) and that `prefers-reduced-motion` can zero.
4. What the owner keeps: accessors, scales, keys, enter/update/exit, easing, stagger. A `Marks` spec
   reads like a D3 chain turned into an object literal (§2.3).

Rejected alternatives, one line each:

- **`d3-selection` on a detached custom-element tree, mirrored to the scene**: real D3 syntax, but
  two representations to keep in sync, string-typed values, no instancing, uninjectable clock.
- **Fake DOM nodes wrapping `Object3D`**: couples us to D3 internals for the same costs.
- **A-Frame + D3** (entities are real DOM nodes, so D3 binds natively): a second engine and render
  loop, no instancing, unknown Spark integration.
- **React Three Fiber**: a reconciler between the data and the objects, which is the opposite of
  "D3 drives Three".

If the owner still wants literal `d3.select(...)` on scene objects after using `Marks`, the cheapest
route is the fake-node adapter for low-cardinality objects only (a handful of models). It is
deliberately **not built** now.

### 2.2 Design

Two primitives, both built on `keyedJoin`:

- **`Marks<D>`**: many instances of one geometry. Channels (`position`, `scale`, `quaternion`,
  `color`, custom float attributes) are accessors. Each channel is a run of floats per instance;
  transitions interpolate those floats.
- **`ObjectJoin<D, O>`**: a few distinct `Object3D`s (for example one `.glb` clone per datum), with
  `enter`/`update`/`exit` callbacks. No built-in animation; use `Tweens`.

Shader uniforms are not part of the join. Set them on the material and animate them with `Tweens`.

Rules for `Marks` (the acceptance tests in §11 Lane B check each one):

1. `data(rows)` computes keys, then `keyedJoin(prevKeys, nextKeys)`. Duplicate keys throw.
2. **Update**: for each channel float, `from` = the value currently on screen (mid-flight values
   included), `to` = the accessor's new value.
3. **Enter**: `to` = accessor value; `from` = the same, overridden by `spec.enter` channels
   (default `{ scale: 0 }`).
4. **Exit**: `from` = current; `to` = current overridden by `spec.exit` (default `{ scale: 0 }`).
   The instance is removed when its transition ends. A key that returns while exiting is treated as
   an update from its current values. Exiting marks are not pickable.
5. One timeline per `data()` call: start = `clock.now`, plus per-mark `delay`. Value at time `t` is
   `from + (to - from) * ease(clamp((t - start - delay) / duration, 0, 1))`. Quaternions are
   normalized after interpolation. Colours interpolate in three.js's linear working space.
6. `data(rows, { transition: false })`, or a duration of 0, or `reducedMotion`: floats whose target
   changed jump to it; floats whose target did not change keep following the running timeline. This
   lets a hover recolour happen during a height transition without snapping the heights.
7. Scale components are clamped to at least `1e-6`.
8. `object` is a stable `Group`. The `InstancedMesh` inside it is replaced when capacity grows
   (doubling). `frustumCulled = false`. Buffers are flagged `needsUpdate` only on frames that
   changed. The bounding sphere is recomputed when a timeline settles.
9. Instance index → datum is kept in a parallel array. `pick` returns `{ layer, key }`.
10. Geometry that the CPU must know about (anything affecting picking) goes through `position`,
    `scale` and `quaternion`. Custom shaders may change appearance freely; if a vertex shader moves
    vertices, picking will not follow.
11. Custom attributes are single floats, exposed to GLSL as `attribute float <name>;`.

Scale: 10,000 marks × about 14 floats is 140k interpolations and 10k matrix writes per animating
frame, roughly a millisecond. One draw call per layer.

### 2.3 Worked placeholder: N boxes whose height is bound to a number

```ts
// PLACEHOLDER. Not a design proposal.
import { BoxGeometry } from "three";
import { easeCubicOut, scaleLinear, scaleOrdinal, schemeTableau10 } from "d3";
import type { Exhibit } from "../contracts";

interface Row { id: string; group: string; value: number }

export const placeholderBars: Exhibit = {
  id: "placeholder-bars",
  mount({ scene, store, marks }) {
    const W = 0.12; // metres
    const height = scaleLinear().domain([0, 100]).range([0, 1.2]); // value → metres
    const colour = scaleOrdinal<string, string>(schemeTableau10);

    const bars = marks<Row>({
      id: "placeholder-bars",
      geometry: new BoxGeometry(1, 1, 1).translate(0, 0.5, 0), // unit box standing on y = 0
      key: (d) => d.id,
      position: (_d, i) => [(i - 2) * 0.18, 0, 0],
      scale: (d) => [W, height(d.value), W],
      color: (d) => (store.get().hover?.key === d.id ? "#ffffff" : colour(d.group)),
      enter: { scale: [W, 0, W] },
      exit: { scale: [W, 0, W] },
      transition: { duration: 600, ease: easeCubicOut, delay: (_d, i) => i * 40 },
    });
    scene.anchor("warmer-1").add(bars.object); // local +Y is the anchor's surface normal

    let rows: Row[] = [];
    const offData = store.subscribe(
      (s) => s.filters.placeholderSeed,
      (seed) => { rows = makePlaceholderRows(seed); bars.data(rows); }, // enter/update/exit animate
    );
    const offHover = store.subscribe(
      (s) => s.hover,
      () => bars.data(rows, { transition: false }), // recolour now; heights keep animating
    );
    return () => { offData(); offHover(); bars.dispose(); };
  },
};
```

The matching 2D unit is in §6.3. Hovering a 3D bar highlights the SVG bar and the reverse, because
both read `state.hover`.

---

## 3. App shape

**Decision: a custom, class-based TypeScript engine. No React, no other UI framework.** The app is
one canvas, one frame loop, and D3-managed SVG. React's job is diffing a DOM tree, which D3 joins
already do for the charts, and R3F would put a reconciler between D3 and the three.js objects. The
remaining UI (loading screen, hints, a few panels, a plate HUD) is a few dozen DOM nodes, written
with `d3-selection` or plain DOM calls. This agrees with the owner's leaning.

Rejected: **React + Vite (+ R3F)**: mature, but pushing per-frame state through React is an
anti-pattern and it duplicates the join. **Svelte** (what The Pudding used): pleasant for overlays,
but it adds a compiler and a component model for very little UI.

### 3.1 Modules

```
contracts/  types only; no runtime code except constants
core/       store + reducer, clock, tweens, keyedJoin, small math helpers   (no three, no DOM)
engine/     renderer, Spark, scene loading, tiers, lifecycle                (three + Spark)
nav/        input, player movement, collision, zone/focus, guided moves     (DOM events; no three)
marks/      Marks, ObjectJoin, picking                                      (three; non-DOM d3 only)
overlay/    DOM layers, chart panels, world-anchored elements               (DOM + d3-selection)
data/       typed table loader + generated types                            (fetch only)
debug/      ?debug helpers and the anchor pick tool
exhibits/   the owner's units: each mounts marks + charts against the store
app.ts      composition root: builds everything, defines the frame order
```

Import rules: `core` imports nothing but `contracts`. `engine`, `nav`, `marks`, `overlay`, `data`
import `core` and `contracts`, never each other. Only `app.ts`, `debug` and `exhibits` see across
modules, and exhibits only through `ExhibitContext`.

### 3.2 Single source of truth

`AppState` (§12.2) holds everything two views could disagree about: player pose, mode, zone, focus,
hover, selection, plate, filters, phase, tier, reduced motion. It is a plain immutable object changed
only by `store.dispatch(action)` through a pure reducer.

The mechanism that prevents drift is **batched notification inside one frame**:

- `dispatch` updates the state immediately; `store.get()` is always current.
- Subscribers run only in `store.flush()`, which the frame loop calls once, after input and movement
  and before anything draws. A subscriber runs if its selected value changed.
- So within a frame, the 3D layer and every chart are updated from the same snapshot, then drawn.

Pose is in the store. It changes every frame while moving; that costs one small object per frame and
buys a single mechanism, serializable state (reload after context loss, deep links later) and tests
that drive the app by dispatching actions. Only `nav/` dispatches `pose/set`, `zone/set`,
`focus/set` and `mode/set`.

### 3.3 The frame

`app.ts` holds this sequence as plain code. There is no phase registry or plugin system.

```
1 clock.tick(timestamp)       now, dt (dt clamped to 100 ms)
2 nav.frame(ctx)              input → pose; dispatches pose/zone/focus
3 store.flush()               subscribers: camera ← pose, exhibits call marks.data(), charts update()
4 tweens.frame(ctx)           guided moves, uniform tweens
5 marks.frame(ctx)            interpolate, write instance buffers
6 engine.frame(ctx)           renderer.render(scene, camera)
7 overlay.frame(ctx)          project world-anchored elements, write transforms
```

With `?clock=manual` the `requestAnimationFrame` loop is not started and `window.__app.step(ms)` runs
exactly one frame. Tests use this (§10).

### 3.4 Not built

Router, i18n, undo, state persistence beyond the context-loss reload, plugin system, sound. Sound,
if wanted later, is one module that subscribes to the store and unlocks audio on the existing
"enter" click.

---

## 4. Scene description

### 4.1 World frame

Right-handed, **+Y up, metres, serving-level floor at y = 0**, origin at a named physical point near
the centre of the hall, +X along the main serving line. This is three.js's native frame, so nothing
is flipped at load. All splats, models, anchors and polygons are expressed in it. This adopts the
capture lane's proposal unchanged.

- Yaw: radians about +Y. Yaw 0 looks along −Z. Positive yaw turns left (counter-clockwise seen from
  above). Pitch: positive looks up, clamped to ±60°.
- A 2D point `[x, z]` is a world position on the floor.
- **Anchor frame**: `position` is the attach point (a mark at local `[0,0,0]` sits on the surface).
  Local **+Y is the surface normal**, local **+Z points toward the diner** standing in front of it,
  local **+X is to the diner's right**.

### 4.2 `scene.json`

One file describes a scene. The TypeScript contract is §12.1; a valibot schema in
`engine/manifest.ts` is the runtime validator and must match it. URLs resolve against `assetBase` if
present, otherwise against the manifest's own URL.

```jsonc
{
  "version": 1,
  "id": "dev",
  "assetBase": "https://assets.example.org/scenes/dev/v1/",   // optional
  "splats": [
    { "id": "hall", "url": "splats/hall.rad", "paged": true, "bytes": 61000000, "splats": 3000000 }
  ],
  "splatRender": { "antialiased": true, "maxSh": { "desktop": 2, "mobile": 0 } },
  "cutouts": [
    { "id": "S03", "shape": "box", "position": [4.2, 0.6, -2.5], "quaternion": [0, 0, 0, 1],
      "size": [1.8, 1.2, 0.9], "softEdge": 0.02 }
  ],
  "models": [
    { "id": "warmer-S03", "url": "meshes/warmer.glb", "anchor": "S03" },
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
    "walkable": [ [[-8, -5], [8, -5], [8, 7], [-8, 7]] ],
    "obstacles": [ [[3.2, -3], [5.2, -3], [5.2, -2], [3.2, -2]] ],
    "spawn": { "x": 0, "z": 6, "yaw": 0, "pitch": 0 },
    "proxy": "meshes/collision.glb"
  },
  "capture": { "note": "free-form provenance from the capture lane; not interpreted" }
}
```

Models: `.glb` loaded with `GLTFLoader` plus the meshopt decoder (ships with three.js). A model with
`anchor` is parented to that anchor's group; otherwise `transform` (default identity) places it in
the world. `debug: true` models load only with `?debug`. Draco and KTX2 are **not** wired up.

Procedural geometry needs no manifest entry: an exhibit builds it and adds it to `scene.root` or an
anchor group.

### 4.3 Three scenes, one code path

| Scene | Where | Purpose |
|---|---|---|
| `test` | `public/scenes/test/`, committed, under 200 KB | A generated few-thousand-splat `.ply` (floor and one wall), three box "warmers" as anchors, a rectangular walkable area. Used by CI smoke tests and offline work. |
| `dev` | `public/scenes/dev/scene.json` committed; binaries fetched by `pnpm assets:pull`, git-ignored | Public sample `https://sparkjs.dev/assets/splats/fireplace.spz` (301k splats, 4.4 MB) with a hand-made manifest. Its `transform.quaternion` is `[1,0,0,0]` because the sample is in OpenCV convention. Development only; its licence is not stated, so do not ship it. |
| `arrillaga` | `public/scenes/arrillaga/scene.json` committed; binaries on the asset host | The real scan. |

Selection: `?scene=<id>`, default from `VITE_DEFAULT_SCENE`. **Swapping the manifest is the whole
drop-in.** The engine also boots with `splats: []`, so the capture lane's Plan B (LiDAR mesh plus one
hero splat) and Plan C are manifest changes, not code changes.

---

## 5. Navigation and interaction

### 5.1 Controls

No pointer lock. Overlays need a visible cursor for hovering charts and marks, and pointer lock adds
an onboarding step and an Esc trap. "Life after death?" also ships without pointer lock.

| Input | Action |
|---|---|
| W / ↑, S / ↓ | Walk forward / back, 1.6 m/s |
| ← / → | Turn, 1.8 rad/s |
| A / D | Strafe |
| Mouse drag on canvas | Look (yaw and pitch, 0.003 rad per CSS px) |
| Wheel | Walk along the heading |
| Click without drag (moved < 5 px) | Pick → `selection/set` |
| Pointer move, no button | Pick → `hover/set`, at most once per frame |
| Touch: one-finger drag | Horizontal → turn, vertical → walk, measured from the touch-down point, 12 px dead zone |
| Touch: tap | Pick → select |

Keys are ignored while focus is in a form control. The canvas has `tabindex="0"` and an
`aria-label`. Any movement input during a guided move cancels it.

### 5.2 Collision

Movement is 2D. `nav.walkable` holds outer polygons and `nav.obstacles` holds holes, as `[x, z]`
lists (any winding, not self-intersecting). A position is valid if it is inside a walkable polygon,
outside every obstacle, and at least `nav.radius` from every edge. On an invalid move, slide along
the nearest blocking edge; if that is also invalid, stay put. The camera sits at
`y = nav.eyeHeight`.

This is about 80 lines of pure code with table-driven tests. Rejected: capsule-versus-mesh collision
with `three-mesh-bvh` (a dependency and a harder problem, for a single flat floor). Stairs, ramps
and jumping are not supported.

### 5.3 Zone and focus

- `zone`: the anchor with a `trigger` whose radius contains the player; nearest wins. Leaving
  requires distance > `radius × 1.15`, so the value does not flicker at the edge.
- `focus`: among anchors that have a `surface` or a `trigger`, within 4 m and within 20° of the view
  direction, the one closest to the view direction. Otherwise `null`.

Both are pure functions of the previous value, the pose and the anchors. `nav` computes them
whenever it dispatches a pose.

### 5.4 Guided moves

`nav.flyTo(viewId | pose, { duration })` sets `mode: "guided"`, tweens x, z, yaw (shortest arc) and
pitch on the shared clock, then sets `mode: "free"`. With `reducedMotion` the duration is 0 and the
overlay root gets a CSS class for a brief fade. There is no path planning: the move is a straight
line, so author views that are mutually visible.

### 5.5 Picking

`marks.pick(ndc, camera, proxy)` raycasts the pickable `Marks` layers (`InstancedMesh` gives
`instanceId`), then raycasts `proxy` (the collision mesh, if the manifest has one). A mark is
returned only if it is nearer than the proxy hit, so marks behind a counter cannot be picked through
it. Splats are never raycast.

### 5.6 Not built

Pointer-lock mode, gamepad, click-to-walk, minimap, a virtual joystick widget, path planning.

---

## 6. Overlay charts

### 6.1 Layers

```html
<div id="app">
  <canvas class="gl"></canvas>
  <svg class="ov-lines"></svg>   <!-- full viewport, pointer-events: none; leader lines -->
  <div class="ov-world"></div>   <!-- world-anchored elements, absolutely positioned -->
  <div class="ov-ui"></div>      <!-- CSS grid with slots top/left/right/bottom; panels, HUD -->
  <div class="ov-modal"></div>   <!-- loading, onboarding, errors, fallback -->
</div>
```

Overlay containers have `pointer-events: none`; panels and labels opt back in. Slot placement is CSS
only: on narrow viewports `left` and `right` collapse into a bottom sheet.

### 6.2 Keeping in step without layout thrash

- Panel props come from `select(state)`. `chart.update(props, size)` runs inside `store.flush()`
  when the props change (shallow comparison) or the panel resizes.
- Panel sizes come from one `ResizeObserver`, cached. Nothing reads layout in the frame loop.
- World-anchored elements: in step 7 the overlay projects `at()` with this frame's camera and writes
  `style.transform = translate3d(x, y, 0)`. Elements behind the camera or beyond `maxDistance` get
  `visibility: hidden`. Leader lines are `<line>` attribute writes in the one SVG.
- Labels are **not** occluded by the scan (that needs depth readback). Keep them near their anchors
  and limit their distance.

### 6.3 A chart is a small unit

```ts
// PLACEHOLDER
import { scaleBand, scaleLinear, select } from "d3";
import type { ChartFactory } from "../contracts";

interface Props { rows: { id: string; value: number }[]; hover: string | null }

export const placeholderBarChart: ChartFactory<Props> = (root, store) => {
  const svg = select(root).append("svg").attr("role", "img");
  return {
    update({ rows, hover }, { width, height }) {
      svg.attr("width", width).attr("height", height);
      const x = scaleBand(rows.map((d) => d.id), [0, width]).padding(0.2);
      const y = scaleLinear([0, 100], [height, 0]);
      svg.selectAll("rect").data(rows, (d) => (d as Props["rows"][number]).id).join("rect")
        .attr("x", (d) => x(d.id) ?? 0).attr("width", x.bandwidth())
        .attr("y", (d) => y(d.value)).attr("height", (d) => height - y(d.value))
        .attr("fill", (d) => (d.id === hover ? "#fff" : "#888"))
        .on("pointerenter", (_e, d) =>
          store.dispatch({ type: "hover/set", ref: { layer: "placeholder-bars", key: d.id } }))
        .on("pointerleave", () => store.dispatch({ type: "hover/set", ref: null }));
    },
    destroy() { svg.remove(); },
  };
};

// in an exhibit:
overlay.addPanel({
  id: "placeholder-chart", place: "right", chart: placeholderBarChart,
  select: (s) => ({ rows: currentRows(s), hover: s.hover?.key ?? null }),
});
```

Rules: a chart owns only its `root`; `update` is idempotent and takes everything from `props` and
`size`; it talks back only by dispatching actions. `d3-transition` is allowed inside charts; get
durations from `motionMs(store, ms)`, which returns 0 under reduced motion. Each chart supplies a
text description for screen readers.

A panel's `place` may also be a function returning a world position, which makes it a
world-anchored chart.

---

## 7. Data delivery

### 7.1 Decision: pre-shaped JSON, built from SQL, committed

The EDA lane measured the payloads (`eda/08_web_sizes.py`, re-run today):

| Payload | gzip |
|---|---|
| Dish dictionary, 3,288 names × 10 attributes | 77 KB |
| Occurrences `{date:{hall:{meal:[dish ids]}}}`, 18,170 services | 130 KB |
| Month × hall × meal aggregate, 801 cells | 10 KB |
| Whole slim row-level table (218k rows, no free text) as JSON arrays | 1.6 MB |

Everything a design could want fits in well under 1 MB of gzipped JSON, so the browser gets JSON and
nothing else. Rejected: **DuckDB-WASM** (several MB of WASM and a worker to answer questions that
are fixed at build time); **Parquet/Arrow in the browser** (`hyparquet`, `apache-arrow`: a decoder
and a second data model to save a few hundred KB).

### 7.2 Build step

`uv run data/build.py` (Python + DuckDB, the same toolchain as `eda/`):

1. Opens the unified table read-only through `eda/common.py`'s `connect()`, so the views `d`, `a`,
   `cov` and the `term()` macro are identical to the EDA scripts. Data directory: first CLI
   argument, else `$DINING_DATA_DIR`, else `~/stanford-dining-data-exploration`.
2. Runs every `data/tables/*.sql`. **Adding a derived table is adding one file.** A query that
   worked in an EDA script pastes in unchanged.
3. Writes `public/data/<name>.json`, `public/data/catalog.json` and `src/data/tables.gen.ts`.

Outputs are **committed**. They are small, deterministic (no timestamps), and committing them means
CI and deploys need neither Python nor the parquet. `catalog.json` records the source file's
SHA-256, row count and date range, so the site can state exactly which snapshot it shows.
`uv run data/build.py --check` rebuilds in memory and fails if the committed files differ.

Table file format:

```sql
-- grain: one row per (month, hall, meal)
-- shape: rows
-- col month       observed  Service month, YYYY-MM
-- col hall        observed  Canonical hall name
-- col meal        observed  Breakfast / Lunch / Dinner (Brunch is filed under Lunch upstream)
-- col n_dishes    derived   Count of dish rows
-- col n_veg_inf   inferred  Rows where inferred_vegetarian = 'consistent_yes'
select strftime(date::date, '%Y-%m') as month, hall, meal,
       count(*) as n_dishes,
       count(*) filter (where inferred_vegetarian = 'consistent_yes') as n_veg_inf
from d group by all order by all;
```

- `shape: rows` → an array of objects. `shape: columns` → `{ "col": [...] }`, for tables over about
  20k rows.
- The build **fails** if a result column has no `-- col` line, a `-- col` line names a missing
  column, or the provenance word is not one of the four below.
- Types come from DuckDB's result schema: `VARCHAR`/`DATE` → `string` (cast dates to ISO text in
  SQL), integer and floating types → `number`, `BOOLEAN` → `boolean`, `VARCHAR[]` → `string[]`. A
  column is `| null` only if the built data contains a null.

### 7.3 Provenance

Every shipped column carries exactly one class:

| Class | Meaning | Unified-table columns (examples) |
|---|---|---|
| `observed` | Published by a source; at most mechanically normalized | `date`, `hall`, `meal`, `dish`, `ingredients`, `allergens`, `is_vegan` and the other declared flags, `recipe_id`, `source` |
| `derived` | Computed deterministically from observed fields | counts, shares, `weekday`, `dish_key`, `has_allergen_data` |
| `inferred` | Output of a heuristic or model | `inferred_vegetarian`, `inferred_vegan`, `p_vegan`, `*_confidence`, `label_conflict`, `diet_drift`, `placeholder_like`, `official_match`, `service_validity` |
| `annotated` | A human judgment | rows decided by `hours_overrides.csv` (`validity_source` names it), `quality_note`, hand labels |

A column built from mixed inputs takes the weakest class among them (`observed` < `derived` <
`inferred`, `annotated`). `build.py` keeps a dictionary of source-column classes and fails if a
table re-exports a source column under a different class. The loader exposes the catalog, so any
chart can label its fields.

### 7.4 Typed loading

```ts
import { loadTable, catalog } from "../data";
const rows = await loadTable("service_counts"); // ServiceCountsRow[], typed from tables.gen.ts
catalog().tables.service_counts.columns;        // [{ name, type, provenance, description }]
```

`loadTable` fetches once and caches. Tables needed for the first view are awaited before
`phase: "ready"`; the rest load on demand. There is no runtime schema validation of tables, because
the types and the files are generated together.

---

## 8. Performance, loading and failure modes

Budgets (targets, checked by hand with `?stats`; none is an automated test):

| Budget | Target |
|---|---|
| JavaScript, gzip | ≤ 1.5 MB (three + Spark measured at 1.09 MB) |
| Data before `ready`, gzip | ≤ 1 MB |
| Scene on disk | ≤ 80 MB total `.rad`; streamed, never required in full |
| Bytes before the first interactive view (desktop) | ≤ 12 MB |
| Frame rate | Desktop (M1 Pro class, pixel ratio 1.5): 60 fps with up to 5k marks. Mobile: 30 fps. |
| App CPU per frame (steps 2–5 and 7) | ≤ 4 ms |

- **Tiers**: `mobile` if `matchMedia("(pointer: coarse)")` matches and the short screen side is
  under 820 CSS px; otherwise `desktop`. Override with `?tier=`. A tier sets only the table in §1.4.
- **Loading UX**: `index.html` contains inline "loading" markup that paints before any script.
  `engine.loadScene` reports `LoadProgress` (§12.4). `phase` becomes `ready` when the manifest has
  parsed, models have loaded, every `SplatMesh.initialized` has resolved and the first-view tables
  have arrived. Paged `.rad` files then keep refining. An "enter" button gates the first view (it is
  also the gesture that would unlock audio).
- **Tab hidden**: stop the loop on `visibilitychange`; restart on return, with `dt` clamped.
- **WebGL context loss**: on `webglcontextlost`, call `preventDefault()`, stop the loop, save
  `{ pose, selection, plate, filters }` to `sessionStorage`, and show a "Reload" button. On load, a
  saved snapshot is restored once and cleared. No in-place GPU recovery is attempted: Spark's
  behaviour after restore is **[unverified]** and a reload is reliable.
- **No WebGL2**: test `canvas.getContext("webgl2")` before creating the engine. If it is null, show
  a static panel (short text, a poster image, a link to the video). There is no 2D-only version of
  the piece. ("Life after death?" hangs on its loading screen in this case; we show a message.)
- **`prefers-reduced-motion`**: mirrored into `state.reducedMotion` and updated on change. `Marks`
  transitions and `Tweens` run with duration 0, guided moves cut, and charts get 0 from `motionMs`.

---

## 9. Tooling

| Item | Choice |
|---|---|
| Package manager | pnpm 10.13 (`packageManager` field); Node 24 (`.nvmrc`, `engines`) |
| Runtime deps (exact pins) | `three@0.186.1`, `@sparkjsdev/spark@2.4.0`, `d3@7.9.2`, `valibot@1.5.0` |
| Dev deps (exact pins) | `typescript@7.0.2`, `vite@8.3.7`, `vitest@5.1.0`, `@playwright/test@1.65.0`, `@biomejs/biome@2.6.6`, `@types/three@0.186.0`, `@types/d3@7.4.3` |
| Vite | `base: "./"`, `build.target: "es2023"`, no plugins. Shaders are imported with `?raw`. |
| TypeScript | `strict`, `noUncheckedIndexedAccess`, `noImplicitOverride`, `verbatimModuleSyntax`, `moduleResolution: "bundler"`, `skipLibCheck: true` (Spark's types were built against three 0.180) |
| Lint and format | Biome only: `biome ci` in CI, `biome check --write` locally. Rejected: ESLint + Prettier (two tools, and typescript-eslint support for TS 7 is one more thing to check). |
| Python | `uv` with inline script dependencies, as `eda/` already does. No project-level Python environment. |

All versions were read from the npm registry today. **Lanes do not edit `package.json`**; the
skeleton commit pins everything. A lane that needs a new dependency asks the lead.

`valibot` validates one thing, the scene manifest, where a hand-written validator for nested JSON
would be long and easy to get wrong.

### 9.1 Directory layout

```
index.html  package.json  pnpm-lock.yaml  tsconfig.json  vite.config.ts  biome.json  playwright.config.ts
.github/workflows/ci.yml  deploy.yml
docs/          architecture.md, research/
eda/           EDA lane (Python); not touched by builders
data/          build.py, test_build.py, tables/*.sql
public/
  data/        generated JSON + catalog.json (committed)
  scenes/      test/ (committed), dev/scene.json, arrillaga/scene.json; binaries git-ignored
scripts/       assets-pull.mjs, scene/make-test-scene.mjs, scene/build-rad.sh, scene/validate-scene.mjs
src/
  main.ts  app.ts
  contracts/  core/  engine/  nav/  marks/  overlay/  data/  debug/  exhibits/
e2e/           Playwright smoke tests
```

Unit tests sit next to their source as `*.test.ts`.

### 9.2 CI and deploy

- `ci.yml` (pull requests and pushes): `pnpm install --frozen-lockfile` → `biome ci` →
  `tsc --noEmit` → `vitest run` → `uv run --with pytest --with duckdb pytest data` → `vite build` → Playwright
  smoke tests against `vite preview`, Chromium launched with
  `--use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist`.
- `deploy.yml` (push to `main`): build, then `actions/upload-pages-artifact` and
  `actions/deploy-pages`.
- **Static host: GitHub Pages.** The repository is already there, it needs no secrets, and course
  staff have pointed students to it. The build is a plain `dist/` with relative paths, so Cloudflare
  Pages or Vercel are drop-in alternatives.

### 9.3 Large assets

**Scene binaries live in a Cloudflare R2 bucket**, under immutable versioned paths
(`scenes/arrillaga/v3/…`). The committed `scene.json` points at them through `assetBase`. R2 serves
range requests (needed for paged `.rad`), has no egress fees and a 10 GB free tier, and takes a CORS
rule allowing `GET` and `HEAD` with the `Range` header. Upload with `rclone` or `wrangler`.

Rejected: **git LFS** (quotas, and Pages does not serve LFS objects without extra CI work);
**GitHub release assets** (no CORS headers, so the browser cannot fetch them); **committing binaries**
(100 MB file limit and permanent history bloat).

Fallback if the owner has no Cloudflare account: a separate public repository served by GitHub
Pages, used only as an asset host (files under 100 MB each, site under 1 GB). Only `assetBase`
changes.

`pnpm assets:pull` reads a short list of `{ url, path, sha256 }` and downloads the dev sample (and
later the real scan) into `public/scenes/`, so local work does not depend on the bucket.

---

## 10. Testing

Rules: no assertion depends on wall-clock time or machine load. Time comes from an injected clock.
No test restates the implementation; each one states a behaviour someone could break.

**Unit tests (Vitest, Node environment, no DOM, no GPU):**

| Area | What is asserted |
|---|---|
| `core/join` | enter/update/exit for added, removed, reordered and unchanged keys; duplicate keys throw |
| `core/store` | reducer cases; subscribers fire only in `flush`, only when the selection changed, once per flush even after several dispatches |
| `core/tween` | with a manual clock: value at chosen times, cancel, zero duration, reduced motion |
| `nav` | collision (inside, wall slide, corner, obstacle, radius); zone hysteresis; focus cone; yaw shortest arc; `integrate` moves exactly `speed × dt` |
| `engine/manifest` | all three committed manifests parse; each kind of invalid manifest gives an error naming the path; URL resolution with and without `assetBase` |
| `marks` | the §2.2 rules, by reading instance matrices and colours after `data()` and `frame()` with a manual clock (`InstancedMesh` is plain JS and needs no GL context) |
| `overlay` | the pure projection function: on screen, behind camera, beyond `maxDistance` |
| `data` (pytest) | header parsing, type mapping, provenance failures, against an in-memory DuckDB table |

**Browser smoke tests (Playwright, `?scene=test&clock=manual`, four tests):**

1. Boots to `phase: "ready"`. A known mesh pixel has the expected colour after one `step`. A splat
   pixel differs from the clear colour (`expect.poll`, because Spark sorts in a worker).
2. Pick: a real mouse click at the projected position of a known mark sets `state.selection` to its
   key.
3. Walk: hold ↑, call `step(16)` a fixed number of times; the pose has moved the exact expected
   distance and `state.zone` is the test anchor.
4. With `getContext` stubbed to return `null`, the fallback panel is visible.

`window.__app = { store, step, project }` exists only when the URL has `test=1`.

**Deliberately not tested:** screenshots or golden images (splat sorting is asynchronous and GPUs
differ); frame rate; Spark's internals; how any chart looks; touch gestures on real devices and the
real scan (both are a manual checklist before each review); the deploy.

---

## 11. Initial build plan

### 11.0 Step 0: skeleton commit (lead, strongest model, before any lane forks)

One commit on `main` containing:

- All tooling files, `package.json` with every pin, the lockfile, CI workflows.
- `src/contracts/**` exactly as in §12.
- `src/core/**` **fully implemented with tests**: `store.ts` (store + reducer + `shallowEqual` +
  `motionMs`), `clock.ts` (rAF clock and `ManualClock`), `tween.ts`, `join.ts`.
- A stub `index.ts` in each of `engine/`, `nav/`, `marks/`, `overlay/`, `data/`, `debug/` exporting
  the factory named in §12.6 with the right signature and a body that throws `"not implemented"`.
- `src/app.ts` and `src/main.ts` wiring the stubs in the §3.3 order, so the project type-checks from
  the first commit.
- `public/scenes/test/scene.json` with `splats: []` (Lane A adds the generated splat).

After Step 0, a lane changes **only** the files it owns.

### 11.1 Lanes

| Lane | Model | Owns | Starts |
|---|---|---|---|
| A. Engine and scene | **Strongest** | `src/engine/**`, `src/app.ts`, `src/main.ts`, `index.html`, `public/scenes/**`, `scripts/assets-pull.mjs`, `scripts/scene/make-test-scene.mjs`, `e2e/**`, `playwright.config.ts` | Day 1 |
| B. Marks and overlay | **Strongest** | `src/marks/**`, `src/overlay/**` | Day 1 |
| C. Navigation | Standard | `src/nav/**` | Day 1 |
| D. Data build | Standard | `data/**`, `src/data/**`, `public/data/**` | Day 1 |
| E. Debug and scene tools | Standard | `src/debug/**`, `scripts/scene/build-rad.sh`, `scripts/scene/validate-scene.mjs` | After A merges `loadScene` |

A and B need the strongest model: A integrates a young library and owns lifecycle and failure modes;
B is the correctness-critical core (join, interruptible transitions, instance buffers, picking). C,
D and E are prescriptive and mostly pure logic.

**Lane A: engine and scene.**
Scope: `createEngine`; renderer and Spark setup per §1.4; manifest validation and URL resolution;
`loadScene` (splats, cutouts, models, anchor groups, proxy) with progress; `setCutout`; tiers;
resize; visibility pause; context-loss reload; no-WebGL2 fallback; loading markup; the generated
test splat (a minimal binary PLY writer); the four smoke tests.
Acceptance: `?scene=test` and `?scene=dev` both reach `ready`. In the test scene, toggling a cutout
changes a probed pixel (`expect.poll`). An unknown anchor id throws with the id in the message. All
§10 engine unit tests and the four smoke tests pass on CI.
Out of scope: anything in §1.5; any movement or input.

**Lane B: marks and overlay.**
Scope: `Marks` per §2.2; `ObjectJoin`; `pick` per §5.5; `createOverlay` with `addPanel`, `addLabel`,
leader lines and the slot CSS.
Acceptance: every numbered rule in §2.2 has a unit test using a manual clock. The §2.3 example
type-checks once a `makePlaceholderRows` function is supplied. With 10,000 marks, one `data()` plus one `frame()` allocates no per-mark objects
(checked by reading the code, not by a timing test). Overlay projection tests pass.
Out of scope: per-instance opacity as a built-in channel; GPU id-buffer picking; label occlusion;
text rendered in 3D.

**Lane C: navigation.**
Scope: §5.1–5.4. Pure functions `resolveMove`, `integrate`, `computeZone`, `computeFocus`,
`shortestYaw`; an input layer mapping DOM events to an intent; `createNav`.
Acceptance: the §10 `nav` tests. Under a manual clock, holding ↑ for N steps moves exactly
`N × dt × speed`. Input during a guided move cancels it.
Priority within the lane: keyboard and drag first; touch and `flyTo` second.
Out of scope: §5.6.

**Lane D: data build.**
Scope: `data/build.py` per §7.2–7.3 with `--check`; `data/test_build.py`; two **placeholder** tables
(the dish dictionary and the month × hall × meal aggregate from §7.1) to prove the path;
`src/data/index.ts` (`loadTable`, `catalog`).
Acceptance: adding a `.sql` file and running the build yields a JSON file, a catalog entry and a
typed row interface with no other edit. A missing `-- col` line fails the build with the column
named. `--check` passes on a clean tree.
Out of scope: choosing which tables the visualization needs; any change to the upstream pipeline.

**Lane E: debug and scene tools.**
Scope: `?debug` view (anchor axes and surface outlines, cutout boxes, walkable and obstacle
outlines, proxy wireframe, `debug: true` models, current pose readout); **anchor pick tool** (click →
raycast the proxy or any `debug` model → copy `{ "position": [...], "normal": [...] }` to the
clipboard and console); `?stats` frame-time readout; `build-rad.sh` wrapping Spark's `build-lod` at
the pinned tag; `validate-scene.mjs` (schema, files exist, anchor ids unique, spawn inside walkable).
Acceptance: with `?scene=test&debug=1` every anchor and polygon is drawn where the manifest says;
clicking the test floor copies a position within 1 cm of the expected point.
Out of scope: an editor UI, gizmos, saving manifests from the browser.

### 11.2 Integration (lead, after A–D merge; target Nov 16)

`src/exhibits/placeholder.ts` implements §2.3 and §6.3 against the `test` and `dev` scenes. Done
when: bars stand on the three placeholder anchors; changing a filter animates enter, update and
exit; hovering a 3D bar highlights the SVG bar and the reverse; walking into a trigger changes a
panel; all of it runs under `?clock=manual`.

### 11.3 What slips first if time is short

In order: leader lines, `focus`, guided moves, touch controls, context-loss state restore (keep the
message and reload button), `?stats`. Not negotiable: the store and frame order, `Marks`, manifest
loading with cutouts, keyboard navigation, the data build, the anchor pick tool.

---

## 12. Shared contracts (verbatim; `src/contracts/`)

### 12.1 `scene.ts`

```ts
export type Vec2 = readonly [number, number];
export type Vec3 = readonly [number, number, number];
/** x, y, z, w */
export type Quat = readonly [number, number, number, number];
export type Tier = "desktop" | "mobile";

export interface Pose {
  /** World metres on the floor plane. */
  x: number;
  z: number;
  /** Radians about +Y. 0 looks along -Z; positive turns left. */
  yaw: number;
  /** Radians. Positive looks up. Clamped to ±60°. */
  pitch: number;
}

export interface Transform { position: Vec3; quaternion: Quat; scale: number }

export interface SceneManifest {
  version: 1;
  id: string;
  /** If present, asset URLs resolve against this instead of the manifest URL. */
  assetBase?: string;
  /** May be empty (mesh-only scene). */
  splats: SplatAsset[];
  splatRender: { antialiased: boolean; maxSh: Record<Tier, 0 | 1 | 2 | 3> };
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
  /** Optional lighter file for the mobile tier. */
  mobileUrl?: string;
  /** true only for a .rad built by Spark's build-lod. */
  paged: boolean;
  /** File size, for progress display. */
  bytes: number;
  /** Splat count, for debug display. */
  splats: number;
  /** Default identity. The real scan must omit it: the frame is baked into the file. */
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
  id: string;
  url: string;
  /** Parent to this anchor's group. If absent, `transform` places it in the world. */
  anchor?: string;
  transform?: Transform;
  /** Load only with ?debug. */
  debug?: boolean;
}

export interface Anchor {
  /** Stable id shared with the data lane, e.g. "S03-W2". */
  id: string;
  /** Open set: "tray_well", "station", "screen", ... */
  type: string;
  /** Grouping id. */
  station?: string;
  label?: string;
  /** Attach point, world metres. */
  position: Vec3;
  /** Local +Y = surface normal, +Z = toward the diner, +X = the diner's right. */
  quaternion: Quat;
  /** Usable extent along local X (width) and local Z (depth), centred on `position`. */
  surface?: { width: number; depth: number };
  /** Presence inside this radius (metres, on the floor plane) sets AppState.zone. */
  trigger?: { radius: number };
  /** Not interpreted (source, confidence, notes). */
  meta?: Record<string, unknown>;
}

export interface View { id: string; label?: string; pose: Pose }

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

export const RENDER_ORDER = { splats: 0, afterSplats: 10 } as const;
```

### 12.2 `state.ts`

```ts
import type { Pose, Tier } from "./scene";

export interface MarkRef { layer: string; key: string }
export interface PlateItem { key: string; qty: number }
export type FilterValue =
  | string | number | boolean | null
  | readonly string[] | readonly [number, number];

export interface AppState {
  phase: "loading" | "ready" | "error";
  tier: Tier;
  reducedMotion: boolean;
  pose: Pose;
  mode: "free" | "guided";
  /** Anchor id whose trigger contains the player. */
  zone: string | null;
  /** Anchor id the player is looking at. */
  focus: string | null;
  hover: MarkRef | null;
  selection: MarkRef | null;
  plate: readonly PlateItem[];
  filters: Readonly<Record<string, FilterValue>>;
}

export type Action =
  | { type: "phase/set"; phase: AppState["phase"] }
  | { type: "motion/set"; reduced: boolean }
  | { type: "pose/set"; pose: Pose }
  | { type: "mode/set"; mode: AppState["mode"] }
  | { type: "zone/set"; zone: string | null }
  | { type: "focus/set"; focus: string | null }
  | { type: "hover/set"; ref: MarkRef | null }
  | { type: "selection/set"; ref: MarkRef | null }
  | { type: "plate/add"; key: string; qty?: number }
  | { type: "plate/remove"; key: string; qty?: number }
  | { type: "plate/clear" }
  | { type: "filter/set"; name: string; value: FilterValue }
  | { type: "state/restore"; snapshot: Partial<AppState> };

export interface Store {
  get(): AppState;
  dispatch(action: Action): void;
  /**
   * `listener` runs once immediately, then inside flush() whenever select(state) changed
   * (Object.is, or `equal` if given). Returns an unsubscribe function.
   */
  subscribe<T>(
    select: (s: AppState) => T,
    listener: (value: T, previous: T | undefined) => void,
    equal?: (a: T, b: T) => boolean,
  ): () => void;
  /** Called once per frame by app.ts. */
  flush(): void;
}
```

Adding a state field means: add it to `AppState`, add an action, add a reducer case, add a reducer
test. Nothing else needs registering.

### 12.3 `frame.ts`

```ts
import type { PerspectiveCamera } from "three";

export interface Clock {
  /** Milliseconds since start, monotonic. */
  readonly now: number;
  /** Milliseconds since the previous frame, clamped to 100. */
  readonly dt: number;
  readonly frame: number;
}
export interface ManualClock extends Clock { advance(ms: number): void }

export interface FrameContext {
  readonly clock: Clock;
  readonly camera: PerspectiveCamera;
  /** CSS pixels. */
  readonly viewport: { readonly width: number; readonly height: number };
}
export interface FrameSystem { frame(ctx: FrameContext): void }

export interface TweenOptions { duration: number; delay?: number; ease?: (t: number) => number }
export interface Tweens extends FrameSystem {
  /** onUpdate receives eased progress in [0, 1]. Returns a cancel function. */
  start(opts: TweenOptions, onUpdate: (t: number) => void, onDone?: () => void): () => void;
}
```

### 12.4 `engine.ts`

```ts
import type { Object3D, PerspectiveCamera, Scene, WebGLRenderer } from "three";
import type { FrameSystem } from "./frame";
import type { SceneManifest } from "./scene";

export interface LoadProgress {
  stage: "manifest" | "models" | "splats" | "ready";
  loadedBytes: number;
  /** 0 when unknown (paged files). */
  totalBytes: number;
}

export interface LoadedScene {
  readonly manifest: SceneManifest;
  /** World root. Add world-space objects here. */
  readonly root: Object3D;
  /** Group at the anchor's position and orientation. Throws on an unknown id. */
  anchor(id: string): Object3D;
  /** Throws on an unknown id. */
  model(id: string): Object3D;
  setCutout(id: string, enabled: boolean): void;
  /** Collision proxy, or null. Not in the rendered scene. */
  readonly proxy: Object3D | null;
}

export interface Engine extends FrameSystem {
  readonly renderer: WebGLRenderer;
  readonly scene: Scene;
  readonly camera: PerspectiveCamera;
  loadScene(manifestUrl: string, onProgress: (p: LoadProgress) => void): Promise<LoadedScene>;
  resize(width: number, height: number): void;
  dispose(): void;
}
```

### 12.5 `marks.ts`, `overlay.ts`, `exhibit.ts`

```ts
// marks.ts
import type { BufferGeometry, Camera, Color, Group, Material, Object3D } from "three";
import type { FrameSystem } from "./frame";
import type { Quat, Vec2, Vec3 } from "./scene";
import type { MarkRef } from "./state";

export type Accessor<D, V> = V | ((d: D, i: number) => V);
/** Any CSS colour string D3 produces, a hex number, or a THREE.Color. */
export type ColorValue = string | number | Color;

export interface Channels<D> {
  /** Layer-local metres. Default [0, 0, 0]. */
  position?: Accessor<D, Vec3>;
  /** Default 1. */
  scale?: Accessor<D, Vec3 | number>;
  /** Default identity. */
  quaternion?: Accessor<D, Quat>;
  /** Default "#ffffff". */
  color?: Accessor<D, ColorValue>;
  /** Custom per-instance floats; GLSL sees `attribute float <name>;`. */
  attributes?: Record<string, Accessor<D, number>>;
}

export interface TransitionSpec<D> {
  /** Milliseconds. */
  duration: number;
  ease?: (t: number) => number;
  delay?: Accessor<D, number>;
}

export interface MarkSpec<D> extends Channels<D> {
  /** Layer id; becomes MarkRef.layer. */
  id: string;
  /** Unit geometry whose origin is the mark's attach point. */
  geometry: BufferGeometry;
  /** Default: opaque MeshBasicMaterial. */
  material?: Material;
  /** Default String(i). */
  key?: (d: D, i: number) => string;
  /** Starting values for entering marks. Default { scale: 0 }. */
  enter?: Channels<D>;
  /** Final values for exiting marks. Default { scale: 0 }. */
  exit?: Channels<D>;
  /** Default { duration: 0 }. */
  transition?: TransitionSpec<D>;
  /** Default true. */
  pickable?: boolean;
}

export interface Marks<D> {
  readonly id: string;
  /** Stable. Add it to scene.root or an anchor group. */
  readonly object: Group;
  /** Keyed join; re-evaluates every accessor. `transition: false` applies changes instantly. */
  data(rows: readonly D[], opts?: { transition?: TransitionSpec<D> | false }): this;
  datum(key: string): D | undefined;
  dispose(): void;
}

export interface ObjectJoinSpec<D, O extends Object3D> {
  key?: (d: D, i: number) => string;
  /** Create the object. The join adds it to the parent. */
  enter(d: D, i: number): O;
  /** Called for entering and persisting objects on every data(). */
  update?(obj: O, d: D, i: number): void;
  /** Default: remove immediately. Call done() to remove after an animation. */
  exit?(obj: O, d: D, done: () => void): void;
}
export interface ObjectJoin<D, O extends Object3D> {
  data(rows: readonly D[]): this;
  get(key: string): O | undefined;
  dispose(): void;
}

export interface MarksRegistry extends FrameSystem {
  create<D>(spec: MarkSpec<D>): Marks<D>;
  objects<D, O extends Object3D>(parent: Object3D, spec: ObjectJoinSpec<D, O>): ObjectJoin<D, O>;
  /** ndc in [-1, 1]. `occluder` hits nearer than a mark hide it. */
  pick(ndc: Vec2, camera: Camera, occluder: Object3D | null): MarkRef | null;
}
```

```ts
// overlay.ts
import type { FrameSystem } from "./frame";
import type { Vec3 } from "./scene";
import type { AppState, Store } from "./state";

export interface Size { width: number; height: number }
export interface Chart<P> { update(props: P, size: Size): void; destroy(): void }
export type ChartFactory<P> = (root: HTMLElement, store: Store) => Chart<P>;
export type Slot = "top" | "left" | "right" | "bottom";
/** A screen slot, or a function giving a world position (null hides). */
export type Placement = Slot | (() => Vec3 | null);

export interface Overlay extends FrameSystem {
  /** `select` returning null hides the panel. Returns a remove function. */
  addPanel<P>(opts: {
    id: string;
    place: Placement;
    chart: ChartFactory<P>;
    select: (s: AppState) => P | null;
  }): () => void;
  /** World-anchored element, moved with transform only. Returns a remove function. */
  addLabel(opts: {
    id: string;
    el: HTMLElement;
    at: () => Vec3 | null;
    leader?: boolean;
    /** Metres. Default 12. */
    maxDistance?: number;
  }): () => void;
  /** For custom UI (HUD, plate). */
  readonly ui: HTMLElement;
}
```

```ts
// exhibit.ts
import type { Object3D } from "three";
import type { LoadedScene } from "./engine";
import type { Tweens } from "./frame";
import type { Marks, MarkSpec, ObjectJoin, ObjectJoinSpec } from "./marks";
import type { Overlay } from "./overlay";
import type { Store } from "./state";

export interface ExhibitContext {
  store: Store;
  scene: LoadedScene;
  overlay: Overlay;
  tweens: Tweens;
  marks<D>(spec: MarkSpec<D>): Marks<D>;
  objects<D, O extends Object3D>(parent: Object3D, spec: ObjectJoinSpec<D, O>): ObjectJoin<D, O>;
}
export interface Exhibit {
  id: string;
  /** May return a cleanup function. Load tables with `loadTable` from src/data. */
  mount(ctx: ExhibitContext): void | (() => void) | Promise<void | (() => void)>;
}
```

```ts
// data.ts
export type Provenance = "observed" | "derived" | "inferred" | "annotated";
export interface ColumnInfo {
  name: string;
  /** TypeScript type as text, e.g. "string", "number | null". */
  type: string;
  provenance: Provenance;
  description: string;
}
export interface TableInfo {
  grain: string;
  shape: "rows" | "columns";
  rows: number;
  columns: ColumnInfo[];
}
export interface Catalog {
  /** The unified-table snapshot every table was built from. */
  source: { sha256: string; rows: number; dateMin: string; dateMax: string };
  tables: Record<string, TableInfo>;
}
```

`Tables` (table name → row array type) is generated into `src/data/tables.gen.ts`. Step 0 commits it
as an empty interface.

### 12.6 Factory signatures each lane must export

```ts
// src/core (Step 0)
export function createStore(initial: AppState): Store;
export function reduce(state: AppState, action: Action): AppState;
export function shallowEqual<T>(a: T, b: T): boolean;
export function motionMs(store: Store, ms: number): number;
export function createClock(): Clock & { tick(timestampMs: number): void };
export function createManualClock(): ManualClock;
export function createTweens(clock: Clock, store: Store): Tweens;
export interface JoinResult {
  /** Indices into nextKeys. */
  enter: number[];
  /** [index into prevKeys, index into nextKeys] */
  update: Array<[number, number]>;
  /** Indices into prevKeys. */
  exit: number[];
}
export function keyedJoin(prevKeys: readonly string[], nextKeys: readonly string[]): JoinResult;

// src/engine (Lane A)
export function createEngine(canvas: HTMLCanvasElement, opts: { tier: Tier; debug: boolean }): Engine;
export function parseManifest(json: unknown, manifestUrl: string): SceneManifest; // throws, naming the path

// src/nav (Lane C)
export interface PointerHandler { move(ndc: Vec2 | null): void; click(ndc: Vec2): void }
export interface Nav extends FrameSystem {
  flyTo(target: string | Pose, opts?: { duration?: number }): void;
  dispose(): void;
}
export function createNav(opts: {
  target: HTMLElement; store: Store; manifest: SceneManifest; tweens: Tweens; pointer: PointerHandler;
}): Nav;

// src/marks (Lane B)
export function createMarks(clock: Clock, store: Store): MarksRegistry;

// src/overlay (Lane B)
export function createOverlay(root: HTMLElement, store: Store): Overlay;

// src/data (Lane D)
export function loadTable<K extends keyof Tables>(name: K): Promise<Tables[K]>;
export function catalog(): Catalog;

// src/debug (Lane E)
export function installDebug(ctx: { engine: Engine; scene: LoadedScene; store: Store; overlay: Overlay }): void;
```

`app.ts` connects them: `PointerHandler.move` and `.click` call `marks.pick(ndc, camera,
scene.proxy)` and dispatch `hover/set` and `selection/set`; a store subscription on `s.pose` writes
the camera.

---

## 13. Requirements and questions for the capture lane

The renderer side owns the manifest and anchor contract. §12.1 is the single version.

### 13.1 Deliverables

| File | Requirement |
|---|---|
| `scene.json` | Conforms to §12.1. Contains anchors, cutouts, views and nav polygons inline. Pipeline metadata (transform chain, trainer and versions, capture date, origin description) goes under `capture`. |
| `splats/*.rad` | Built with Spark's `build-lod` at tag `v2.4.0`: `build-lod --quality --max-sh=2 <master.ply>`. Already in the world frame (§4.1): no `transform`. **Prefer one file for the whole hall**; at most about 6. Total at most 80 MB. Trained **with** anti-aliasing. |
| `meshes/collision.glb` | Hand-authored boxes, at most 5k triangles, same frame. Used for pick occlusion and anchor picking. Need not be watertight. |
| `meshes/<model>.glb` | Replacement models. glTF 2.0, uncompressed or meshopt. No Draco, no KTX2. Authored either in the world frame or in an anchor's local frame (§4.1) with `anchor` set. |
| `meshes/calibration.glb`, `meshes/lidar_reference.glb` | Listed as `models` with `debug: true`. Never shipped to users. |
| Master `.ply` | Kept by the capture lane; not shipped. |

Budgets: Spark's defaults decide what is drawn (2.5M splats desktop, 1.5M iOS, 1M Android), so the
`.rad` may hold the full cleaned scene (up to about 4M splats) as long as the file total stays under
80 MB. Frame targets: 60 fps desktop, 30 fps mobile.

### 13.2 Answers to the twelve questions (§7.2 of the capture report)

1. **Library and format.** Spark 2.4.0. Ship **`.rad`** built by `build-lod`, loaded with
   `paged: true`. Not SOG, not SPZ. No separate mobile files: Spark picks a per-device budget from
   the one LoD tree. (`mobileUrl` exists as an escape hatch; do not use it unless asked.)
2. **Anti-aliased splats.** Yes, train with `--antialiased`. Spark's default
   (`blurAmount: 0.3`, `preBlurAmount: 0`) is the mip-style mode. It is one setting for the whole
   renderer, so **every** file in a scene must be trained the same way; record it in
   `splatRender.antialiased`. **[docs]**; compare against SuperSplat on the pilot scan.
3. **SH degree.** Spark renders SH0–3. Build the `.rad` with `--max-sh=2` if the total stays under
   80 MB, otherwise `--max-sh=1`. Mobile runs at SH0 through the runtime cap
   (`splatRender.maxSh.mobile = 0`); SH0 is acceptable there. Whether a paged load skips the unused
   SH bytes is **[unverified]**.
4. **Budgets.** Spark's defaults suit us. See §13.1.
5. **Multiple splat objects.** They sort together correctly **[spike]**. Each one has its own LoD
   tree and pipeline, so fewer is better: one hall file is preferred, and zone files are fine if
   training or cleanup is easier that way.
6. **Runtime cutouts.** Yes **[spike]**: oriented boxes and spheres hide splats at runtime, with LoD
   and with paged `.rad`. **Ship uncut files plus `cutouts` in `scene.json`; do not pre-cut
   stations.** Still delete offline what should never be seen (people, below-floor and behind-glass
   reflections).
7. **Occluders.** **No depth-only occluders, and `occluders.glb` is dropped.** The report's
   assumption that a bar behind a scanned counter shows through is not what happens: splats are
   blended over opaque meshes after them, so a scanned surface hides an opaque mesh behind it as far
   as the scan is opaque there **[spike]**. A depth-only proxy would instead cut holes in the scan
   wherever it sticks out past the scanned surface **[spike]**. No interest in Spark `depthWrite`.
   What this implies for capture: a counter front that is thin or holey in the scan will let marks
   show through, so coverage of surfaces that stand in front of data matters.
8. **Camera.** Eye height 1.6 m. Vertical field of view 60° in landscape, 75° in portrait. Pitch
   ±60°. The player is confined to `nav.walkable` minus `nav.obstacles`, with a 0.3 m radius.
   `cameras.json` is not read at runtime: **draw the walkable polygon inside the well-captured
   envelope**, and provide a few `views`.
9. **Frame.** Confirmed as proposed: right-handed, +Y up, metres, floor at y = 0, origin near the
   hall centre, +X along the main serving line. We also plan to run Spark's float32 paged encoding.
10. **Anchor authoring.** Yes: a `?debug` click-to-pick tool that raycasts `collision.glb` or
    `lidar_reference.glb` and copies position and normal as JSON (Lane E, expected about Nov 14).
    Blender empties remain a fine alternative.
11. **Loading.** LoD streaming from one paged `.rad`, coarse to fine. No "mobile first, then
    desktop" swap. Budget: about 12 MB before the first interactive view on desktop, 80 MB total on
    disk. The course sets no cap.
12. **Translucent marks and glass.** Marks are opaque by default. Glass replacements will be blended
    meshes drawn after the splats, which is correct as long as no scanned splats remain inside or
    directly in front of the pane. Cutting the scanned sneeze guards and warmers (a `cutouts` entry
    each) is enough; no larger clear volumes are needed.

### 13.3 What the capture lane must change from its proposal

1. Merge `anchors.json`, `walkable.json` and `scene_manifest.json` into the one `scene.json`.
2. Anchor fields: `type`, `station`, `label`, `position`, `quaternion` stay. `surface` keeps `width`
   and `depth` and **drops `normal`** (the normal is local +Y of `quaternion`). `replaces_scan` is
   dropped; list a `cutouts` entry instead. `source` and `confidence_m` move under `meta`. The
   top-level `frame`, `units` and `up` keys go under `capture`.
3. Follow the anchor frame convention in §4.1 (+Z toward the diner), and add `trigger` to station
   anchors.
4. Drop `occluders.glb`, `walkable.glb`, the pre-cut `station_*` files and the `*.mobile.*` files.
5. Deliver `.rad`, which needs a Rust toolchain for `build-lod` (a 76 s build on the M1 Pro).
6. Use anchor ids agreed with the data lane.

### 13.4 Remaining questions for the capture lane

1. Is the serving level one flat floor everywhere the visitor may walk? Navigation assumes it.
2. Roughly how many cutouts (stations, guards)? Up to a few dozen is expected to be fine; many more
   and we should bake the permanent ones offline with `splat-transform --filter-box`.
3. After the pilot scan: `.rad` size per million splats at SH1 and SH2 for this scene, to settle
   answer 3.
4. Does the pilot `.rad` show position stepping at the far ends of the hall with Spark's default
   encoding? That settles whether `pagedExtSplats` stays on.

---

## 14. Verification record and sources

Spike code and outputs (not part of the repo):
`/private/tmp/claude-501/-Users-zanestjohn-Documents-GitHub-cs448b-final-project/da940de4-c6f3-47e3-8390-aeabcdf2df4a/scratchpad/architecture/spike/`
(`main.js` synthetic compositing probes, `scene.js` real-scan probes, `sw.mjs` Playwright driver).

Not verified by running: anything on a physical phone; Spark after a WebGL context restore;
removing a `SplatEdit` at runtime; `maxSh` on paged files; float16 stepping at hall scale; R2 and
GitHub Pages limits (from memory of their published terms; confirm when setting up).

Sources:

- Spark docs and source at tag v2.4.0: https://sparkjs.dev/docs/ , https://github.com/sparkjsdev/spark , releases https://github.com/sparkjsdev/spark/releases
- GaussianSplats3D status: https://github.com/mkkellogg/GaussianSplats3D
- three.js `GaussianSplat` addon: https://threejs.org/docs/pages/GaussianSplat.html ; https://radiancefields.com/three.js-merges-a-native-gaussian-splat-renderer-for-webgpu-in-r186
- Spark Radix: https://radiancefields.com/spark-radix-brings-webgpu-splat-rendering-to-threejs
- Gaussian Splat Lite: https://discourse.threejs.org/t/gaussian-splat-lite-1-0-webgpu-streaming-lod-and-depth-rendering-for-three-js/94234
- npm registry (`npm view`, 2026-11-10) for every pinned version
- `docs/research/01-prior-art-and-project-spec.md` (course dates, "Life after death?" teardown), `docs/research/02-3d-capture.md`, `eda/08_web_sizes.py`
