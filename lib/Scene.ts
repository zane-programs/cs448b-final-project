import type { Selection } from "d3";
import type { Preferences } from "./a11y/Preferences";
import type { SceneManifest } from "./render/Manifest";
import type { SceneAssets } from "./render/SceneAssets";
import type { SceneView } from "./SceneView";
import type { Walk } from "./walk/Walk";
import type { SceneSelection } from "./world/SceneNode";

/** A d3 selection of one HTML element. */
export type HtmlSelection = Selection<HTMLElement, unknown, null, undefined>;

/** What a loaded space hands to the scene drawn in it. The library makes this; a scene never does. */
export interface Stage {
  world: SceneSelection;
  overlay: HtmlSelection;
  camera: SceneSelection;
  walk: Walk;
  prefers: Preferences;
  assets: SceneAssets;
  view: SceneView;
}

/**
 * A Scene subclass, as a value: what `mount(DemoRoom, "#app")` takes. The class says which
 * scene.json it is drawn in, so the library can load the space before it constructs the scene.
 */
export interface SceneClass<S extends Scene = Scene> {
  /** The address of the space's scene.json. */
  readonly manifestUrl: string;
  /** The scene's name: the heading of the start screen, and what screen readers call the view. */
  readonly title?: string;
  /**
   * How far the scan is dimmed when the reader asks for more contrast: 0 not at all, 1 to black.
   * Left out, the library's default applies.
   */
  readonly calm?: number;
  new (stage: Stage): S;
}

/**
 * One 3D space and everything drawn in and over it. A subclass holds the state and draws it with
 * ordinary D3 (agents/d3-scene.md §4):
 *
 *   class DemoRoom extends Scene {
 *     static readonly manifestUrl = "./scenes/test/scene.json";
 *
 *     hovered: string | null = null;                      // state: plain fields
 *
 *     override build() {                                  // once: fixed structure, events
 *       this.overlay.append("aside").attr("class", "d3s-panel d3s-right").append("svg");
 *       this.walk.on("zone", (id) => this.arrive(id));
 *       this.draw();
 *     }
 *
 *     private draw() {                                    // state → rows → joins
 *       this.world.select("#warmer-1").selectAll("box").data(rows).join("box")
 *           .attr("height", (d) => metres(d.value));
 *       this.overlay.select("svg").datum(rows).call(this.chart);
 *     }
 *   }
 *
 * Everything you draw on is a d3 selection: `world` (3D), `overlay` (HTML and SVG over the view)
 * and `camera`. By the time the constructor runs the space has loaded, so field initialisers may
 * use them.
 */
export abstract class Scene {
  /**
   * The 3D world: the selection of its root node. Each anchor in scene.json is a <group> under
   * it, found by id: `this.world.select("#warmer-1")`. Positions are metres.
   */
  readonly world: SceneSelection;
  /**
   * The HTML layer covering the view. Append anything to it. Give a child the classes
   * `d3s-panel d3s-left` (or -right, -top, -bottom) to dock it at an edge; place anything else
   * with your own CSS.
   */
  readonly overlay: HtmlSelection;
  /** The <camera> node: `this.camera.transition().duration(800).call(this.walk.to, "counter")`. */
  readonly camera: SceneSelection;
  /** The walk behaviour: `this.walk.on("move" | "zone" | "facing", …)`, `this.walk.pose()`. */
  readonly walk: Walk;
  /** scene.json as loaded: anchors, views, the floor plan. */
  readonly manifest: SceneManifest;
  /**
   * What the reader asked for on the start screen: `this.prefers.reducedMotion`, `.moreContrast`,
   * `.moveButtons`, and `this.prefers.on("change", () => this.draw())`. The library already acts
   * on each (transitions become cuts, the scan is dimmed, the buttons appear); read them to make
   * your own drawing follow, for instance a thicker outline under moreContrast.
   */
  readonly prefers: Preferences;
  /** The machinery around the scene. For tests and debugging; a scene does not need it. */
  readonly view: SceneView;

  private readonly assets: SceneAssets;

  constructor(stage: Stage) {
    this.world = stage.world;
    this.overlay = stage.overlay;
    this.camera = stage.camera;
    this.walk = stage.walk;
    this.prefers = stage.prefers;
    this.manifest = stage.assets.manifest;
    this.view = stage.view;
    this.assets = stage.assets;
  }

  /** Says `text` to screen readers, without showing it. For changes a sighted reader just sees. */
  announce(text: string): void {
    this.view.announce(text);
  }

  /** Switches one of scene.json's cutouts (a box or sphere of the scan that is not drawn). */
  cutout(id: string, enabled: boolean): void {
    this.assets.setCutout(id, enabled);
  }

  /** Called once, right after the constructor: put the fixed structure in place, connect events, draw. */
  build(): void | Promise<void> {}
}
