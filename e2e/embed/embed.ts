// A development-only page with two 3D views in 600 × 400 boxes on a scrolling page, for
// e2e/embed.spec.ts: a view goes into any box, and two can share a page.
//
//   just dev (or pnpm dev), then open http://localhost:5173/e2e/embed/

import { select } from "d3";
import { SceneView } from "../../src/engine/SceneView";
import { DemoScene } from "../../src/scenes/DemoScene";

/** The demo scene, with its scene.json named from the site's root: this page is two folders down. */
class EmbeddedRoom extends DemoScene {
  static readonly manifestUrl = "/scenes/test/scene.json";
}

const views = ["#left", "#right"].map((selector) => new SceneView(select(selector)));
Object.assign(window, { __views: views });
await Promise.all(views.map((view) => view.show(EmbeddedRoom)));
