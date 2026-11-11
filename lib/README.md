# d3-scene

D3, extended to a walkable 3D scene and what is laid over it. You write D3 (selections, joins,
attributes, transitions, scales, `selection.call()` components) and it draws in a Gaussian-splat
scan as well as on the page.

```ts
import * as d3 from "d3";
import { mount, Scene } from "d3-scene";
```

This file is the reference: every name the library exports. `docs/architecture.md` is the guide
(how to write a scene, with examples), and `lib/examples/DemoScene.ts` is a complete placeholder
scene. `agents/d3-scene.md` records the design decisions.

## `mount(SceneClass, target, options?)`

Starts a scene in an element of the page and resolves with it once it is built and drawing.
`target` is an element or a CSS selector. The scene fills the element and expects to be the whole
experience on the page: it listens for keys on the window.

| Option        |                                                                                                                  |
| ------------- | ---------------------------------------------------------------------------------------------------------------- |
| `debug`       | Draw the debug view over the scene.                                                                              |
| `startScreen` | `false` skips the start screen. For tests: the start screen is where a reader chooses the accessibility options. |

If the scene cannot be shown (no WebGL 2, a file that does not load, an error in `build()`), the
reason is put on the page and the promise rejects.

## `Scene`

Extend it, one class per space.

| On the class         |                                                                                           |
| -------------------- | ----------------------------------------------------------------------------------------- |
| `static manifestUrl` | The address of the space's `scene.json`. Required.                                        |
| `static title`       | The scene's name: the start screen's heading, and what screen readers call the view.      |
| `static calm`        | How far the scan is dimmed under "more contrast": 0 not at all, 1 to black. Default 0.55. |

| On the instance  |                                                                                            |
| ---------------- | ------------------------------------------------------------------------------------------ |
| `world`          | Selection of the root 3D node. Each anchor in `scene.json` is a `<group id="…">` under it. |
| `overlay`        | Selection of the HTML layer over the view.                                                 |
| `camera`         | Selection of the `<camera>` node.                                                          |
| `walk`           | The walk behaviour (below).                                                                |
| `manifest`       | `scene.json` as loaded: `anchors`, `views`, `nav`.                                         |
| `prefers`        | What the reader chose: `reducedMotion`, `moreContrast`, `moveButtons`; `.on("change", …)`. |
| `announce(text)` | Says `text` to screen readers through a polite live region.                                |
| `cutout(id, on)` | Switches one of `scene.json`'s cutouts of the scan.                                        |
| `build()`        | Called once after the space has loaded. May be `async`. Override it.                       |

## `walk`

|                                |                                                                                                                                                                                                                       |
| ------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `walk.on("move", (pose) => …)` | Every change of the reader's position or direction.                                                                                                                                                                   |
| `walk.on("zone", (id) => …)`   | The anchor whose trigger circle the reader is in, or `null`.                                                                                                                                                          |
| `walk.on("facing", (id) => …)` | The anchor the reader is looking at, or `null`.                                                                                                                                                                       |
| `walk.pose()`                  | `{ x, z, yaw, pitch }`: metres on the floor, radians.                                                                                                                                                                 |
| `walk.zone()`, `walk.facing()` | The current values of the two above.                                                                                                                                                                                  |
| `walk.sees([x, y, z])`         | Whether a point of the world is in view.                                                                                                                                                                              |
| `walk.to`                      | For `.call()`: `camera.transition().duration(800).call(walk.to, "counter")` moves to a view named in `scene.json`, or to a pose; without a transition it jumps. It turns the short way round. Walking input stops it. |

As on any D3 behaviour, `"zone.mine"` adds a second listener under its own name, and
`.on("zone.mine", null)` removes it.

## 3D tags

| Tag                                  | Draws                                                                                                                             | Its own attributes                                             |
| ------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| `group`                              | nothing; holds other nodes. Anchors are groups.                                                                                   |                                                                |
| `box`, `cylinder`, `sphere`, `plane` | a unit shape. Box and cylinder stand on y = 0.                                                                                    |                                                                |
| `mesh`                               | any geometry and material: `.property("geometry", g).property("material", m)`                                                     |                                                                |
| `model`                              | a glTF or GLB file                                                                                                                | `href`. Events: `load`, `error` (`event.message`).             |
| `text`                               | a line of text in the world: `.text(…)`                                                                                           | `font-size` (metres), `text-anchor` (`start`, `middle`, `end`) |
| `line`                               | a straight line                                                                                                                   | `x1 y1 z1 x2 y2 z2`, `stroke`, `stroke-width` (pixels)         |
| `html`                               | ordinary HTML and SVG placed in the world; append to it. Always in front of the scan. One CSS pixel is one millimetre at scale 1. | `size="screen"`: face the reader at the size its CSS says      |
| `camera`                             | the reader's eye; `scene.camera`                                                                                                  | `x`, `z`, `yaw`, `pitch`, `fov` (degrees)                      |

## Attributes every node has

| Attribute                                       |                                                                                                                                                                                                               |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `x`, `y`, `z`, `position`                       | Metres, in the parent's frame.                                                                                                                                                                                |
| `rx`, `ry`, `rz`, `rotation`, `quaternion`      | Radians.                                                                                                                                                                                                      |
| `scale`, `width`, `height`, `depth`, `size`     | `size` is `[width, height, depth]`.                                                                                                                                                                           |
| `matrix`                                        | The whole local transform, as 16 numbers (`matrix.elements` of a `THREE.Matrix4`): for a shear or a mirror. While set it stands in for position, rotation and scale; `.attr("matrix", null)` gives them back. |
| `visible`                                       |                                                                                                                                                                                                               |
| `fill`, `opacity`                               | On marks, text and models. On a model, every part is tinted; each node has materials of its own.                                                                                                              |
| `shading`                                       | `"flat"` (unlit, the default for shapes), `"lit"`, `"toon"`.                                                                                                                                                  |
| `face`                                          | `"camera"`: keep turned toward the reader.                                                                                                                                                                    |
| `u-<name>`                                      | A uniform of the node's shader material.                                                                                                                                                                      |
| `id`, `class`                                   | For `select("#id")`, `selectAll("box.kind")`. Selectors are a tag, `#id`, `.class` or a compound of them.                                                                                                     |
| `aria-label`, `role`, `tabindex`, `aria-hidden` | For keyboards and screen readers (`docs/accessibility.md`).                                                                                                                                                   |
| `data-*`                                        | Stored; yours to use.                                                                                                                                                                                         |

Every numeric attribute and every colour transitions. In a transition, give a vector as a string
(`"1,2,3"`) or use its parts (`x`, `y`, `z`): d3's typings for transitions do not take arrays.

Events on 3D nodes: `click`, `pointerenter`, `pointerleave`, and `focus` / `blur` from the
keyboard. `.style()` and `.html()` are for DOM nodes; on a 3D node they are errors that say so.
An `html` node takes both.

## `tag(name, definition)`

Adds a kind of 3D mark.

```ts
tag("tray", {
  create: () => new THREE.Mesh(geometry, material), // the three.js object of each node
  attributes: {
    // beyond the common ones
    tilt: {
      get: (mesh) => mesh.rotation.x,
      set: (mesh, value) => {
        mesh.rotation.x = Number(value);
      },
    },
  },
});
```

`children: true` lets nodes of the tag contain others; `text` says what `.text()` means. The
built-in tags are defined the same way, in `lib/world/tags/`.

## Markdown: `explainer`

`import makeExplainer from "./file.md"` gives a factory; the Vite plugin `lib/markdown/vite.ts`
makes that work.

|                                                                        |                                                                                |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `selection.datum(values).call(explainer, ...args)`                     | Renders it. `values` fills `{{name}}`. `args` are handed on to every D3 block. |
| `explainer.section(i)`                                                 | Show only section `i` (the file is split at lines of `---`); `null` shows all. |
| `explainer.sections`                                                   | How many sections there are.                                                   |
| `explainer.on("linkenter" \| "linkleave" \| "linkclick", (href) => …)` | For links to `#something`. Keyboard focus counts as enter.                     |

A D3 block is `(figure, ...args) => void`: an ordinary component, drawn into a `<figure>` where
its `d3` fence was. The fence holds `import { name } from "./module"`; text after `d3` on the
fence's first line is the figure's caption. Put D3 fences at the document's top level, outside
lists and quotes. Backtick and tilde fences work; examples inside another code fence stay literal.
Blocks from different files can have the same exported name.

## CSS classes

| Class                                                               |                                                                                      |
| ------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| `d3s-panel` with `d3s-top`, `d3s-left`, `d3s-right` or `d3s-bottom` | A child of the overlay docked at an edge.                                            |
| `d3s-scroll`                                                        | A pane that scrolls itself; the wheel over it does not walk. Give it `tabindex="0"`. |
| `d3s-sr-only`                                                       | Text only screen readers get.                                                        |

Colours and sizes are custom properties on `.d3s-scene` (`--d3s-panel-bg`, `--d3s-panel-fg`,
`--d3s-focus`, `--d3s-gap`, `--d3s-side-width`). The library's own controls are in
`.d3s-controls`, an ordinary flex box you can move.

## What the library does not have

A data loader (use `d3.csv`, `d3.json` or your own), a camera that leaves eye height, more than
one view of a scene, and instanced or animated crowds. Each was left out on purpose until a
design needs it.
