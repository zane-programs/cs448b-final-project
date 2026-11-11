import type { Data } from "../engine/Data";
import { Emitter } from "../engine/Emitter";
import type { Navigation } from "../engine/Navigation";
import type { HtmlSelection, Overlay, Slot } from "../engine/Overlay";
import type { SceneManifest, Vec3 } from "../scenegraph/Manifest";
import type { SceneAssets } from "../scenegraph/SceneAssets";
import type { SceneSelection } from "../scenegraph/SceneNode";

/** What a loaded space hands to the scene drawn in it. SceneView makes this; a scene never does. */
export interface Stage {
  /** d3.select(the root scene node). Every anchor in scene.json is a <group> under it. */
  graph: SceneSelection;
  assets: SceneAssets;
  overlay: Overlay;
  nav: Navigation;
  data: Data;
}

/**
 * A Scene subclass, as a value: what `sceneView.show(DemoRoom)` takes. The class says which
 * scene.json it is drawn in, so the view can load the space before it constructs the scene.
 */
export interface SceneClass<S extends Scene = Scene> {
  readonly manifestUrl: string;
  new (stage: Stage): S;
}

/**
 * One 3D space and what is drawn in it. A subclass composes elements and holds their state:
 *
 *   class DemoRoom extends Scene {
 *     static readonly manifestUrl = "./scenes/test/scene.json";
 *
 *     hovered: string | null = null;                          // state: plain fields
 *     readonly bars = new DemoBars3D(this.anchor("warmer-1")); // elements, each on its parent
 *     readonly chart = new DemoBarChart(this.panel("right"));
 *
 *     override build() { …connect events, load data, this.draw()… }
 *     private draw() { …state → rows → this.bars.render(rows); this.chart.render(rows)… }
 *   }
 *
 * By the time the constructor runs the space has loaded, so field initialisers may use
 * anchor(), panel() and label(). A scene may announce events of its own to the page around it.
 */
export abstract class Scene<
  Events extends Record<string, unknown> = Record<never, never>,
> extends Emitter<Events> {
  /** Where the reader is and is looking; `nav.flyTo(view)`; `nav.on("zone" | "focus", …)`. */
  readonly nav: Navigation;
  /** The pipeline's tables: `await this.data.table("…")`. */
  readonly data: Data;
  /** scene.json as loaded: anchors, views, the floor plan. */
  readonly manifest: SceneManifest;

  private readonly stage: Stage;

  constructor(stage: Stage, ...eventNames: (keyof Events & string)[]) {
    super(...eventNames);
    this.stage = stage;
    this.nav = stage.nav;
    this.data = stage.data;
    this.manifest = stage.assets.manifest;
  }

  /** The scene node of an anchor in scene.json: the parent to give an Element3D. */
  anchor(id: string): SceneSelection {
    const anchor = this.stage.graph.select<Element>(`#${id}`);
    if (anchor.empty()) throw new Error(`scene.json has no anchor "${id}"`);
    return anchor;
  }

  /** One of the four panels laid over the 3D view: the parent to give an Element2D. */
  panel(slot: Slot): HtmlSelection {
    return this.stage.overlay.panel(slot);
  }

  /**
   * A new HTML <div> that stays over a point in the room (world metres). Give it text, or any
   * content. Pass a function instead of a point for a label that follows something that moves: it
   * is asked every frame, and returning null hides the label.
   */
  label(at: Vec3 | (() => Vec3 | null)): HtmlSelection {
    return this.stage.overlay.label(typeof at === "function" ? at : () => at);
  }

  /**
   * The layer that covers the whole 3D view, above the panels: for what belongs in no panel, such
   * as a line of text across the middle or a full-view message. Append to it and place what you
   * append with CSS. It lets clicks through unless a child sets `pointer-events: auto`.
   */
  layer(): HtmlSelection {
    return this.stage.overlay.layer();
  }

  /** Switch one of scene.json's cutouts (a box or sphere of the scan that is not drawn). */
  setCutout(id: string, enabled: boolean): void {
    this.stage.assets.setCutout(id, enabled);
  }

  /** Called once, right after the constructor: connect events, load data, draw the first time. */
  build(): void | Promise<void> {}

  /** Called every frame, before drawing. Only for what must follow the camera continuously. */
  tick(_dtSeconds: number): void {}
}
