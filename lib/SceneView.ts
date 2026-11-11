// The machinery around one scene: the canvas, the renderer, the layers over it, the start screen
// and the frame loop. Everything that happens per frame is called from frame(), in order, by name.
//
// A project does not use this class directly; mount() (mount.ts) does:
//
//   const room = await mount(DemoRoom, "#app");
//
// What a reader sees, in order: a message that reports loading, then the scene behind the start
// screen. If loading fails, or the browser has no WebGL 2, a message saying so instead. If the
// browser takes the GPU away later (the WebGL context is lost), a message with a Reload button:
// nothing is restored.
//
// The scene is sized by the element it was given. It expects to be the whole experience on the
// page (agents/d3-scene.md §7, §8): its keys are listened for on the window.
//
// The layers, back to front. Each is one element inside the scene's element:
//
//   canvas.d3s-canvas   the 3D picture. Hidden from screen readers: it is one opaque image.
//   .d3s-marks          the twins of the 3D marks, for keyboards and screen readers (lib/a11y/)
//   .d3s-html3d         <html> nodes, placed in the 3D world by CSS transforms
//   .d3s-overlay        what a scene appends to this.overlay
//   .d3s-controls       the library's own controls: "Accessibility", and the move buttons
//   .d3s-modal          the start screen, loading and error messages

import "./styles/scene.css";
import * as d3 from "d3";
import { Group, Vector3 } from "three";
import { CSS3DRenderer } from "three/examples/jsm/renderers/CSS3DRenderer.js";
import { moveButtons } from "./a11y/moveButtons";
import { Preferences } from "./a11y/Preferences";
import { showStartScreen } from "./a11y/start-screen";
import { Twins } from "./a11y/Twins";
import { DebugView } from "./debug/DebugView";
import type { Anchor, Vec3, View } from "./render/Manifest";
import { Renderer } from "./render/Renderer";
import { installReducedMotion } from "./render/reduced-motion";
import { loadModel, SceneAssets } from "./render/SceneAssets";
import type { HtmlSelection, Scene, SceneClass } from "./Scene";
import { Walk } from "./walk/Walk";
import { ModelCache } from "./world/ModelCache";
import { SceneDocument } from "./world/SceneDocument";
import type { SceneSelection } from "./world/SceneNode";
import { ScenePointer } from "./world/ScenePointer";

export interface SceneViewOptions {
  /** Draw the debug view over the scene (anchors, floor plan, the pick tool, the flash meter). */
  debug?: boolean;
  /**
   * Whether the loaded scene waits behind the start screen. Default true. Turning it off also
   * takes away the reader's first chance to choose the accessibility options, so it is for tests.
   */
  startScreen?: boolean;
}

/** What exists once a scene is showing. */
interface Showing {
  scene: Scene;
  title: string;
  renderer: Renderer;
  html3d: CSS3DRenderer;
  world: SceneDocument;
  walk: Walk;
  pointer: ScenePointer;
  twins: Twins;
  prefers: Preferences;
  debug: DebugView | null;
}

const NO_WEBGL2 =
  "This site draws a 3D scan with WebGL 2, which this browser does not provide. A recent " +
  "Chrome, Edge, Firefox or Safari on a computer or a recent iPhone will show it.";

/** How far "more contrast" dims the scan unless the scene class says otherwise: 0 none, 1 black. */
const DEFAULT_CALM = 0.55;

export class SceneView {
  /** The element the scene fills. */
  readonly root: HtmlSelection;
  /** "loading" until show() has finished one way or the other. Also the root's `data-phase`. */
  phase: "loading" | "ready" | "error" = "loading";

  private readonly options: SceneViewOptions;
  private readonly canvas: HTMLCanvasElement;
  private readonly heading: HtmlSelection;
  private readonly marks: HtmlSelection;
  private readonly html3d: HtmlSelection;
  private readonly overlay: HtmlSelection;
  private readonly controls: HtmlSelection;
  private readonly modal: HtmlSelection;
  private readonly live: HtmlSelection;
  private showing: Showing | null = null;

  private readonly sizeObserver: ResizeObserver;
  private width = 0;
  private height = 0;
  private resized = false;
  private readonly listening = new AbortController();
  private lastMs = 0;
  private rafId = 0;
  private stopped = false; // for good: the context was lost, or dispose() was called

  constructor(target: HTMLElement, options: SceneViewOptions = {}) {
    this.options = options;
    this.root = d3
      .select<HTMLElement, unknown>(target)
      .attr("data-phase", this.phase)
      .classed("d3s-scene", true);
    this.root.selectChildren().remove(); // the static "Loading…" the HTML file shows first

    const layer = (className: string) =>
      this.root.append<HTMLElement>("div").attr("class", className);
    // The page's heading, for screen readers and for anyone listing the headings; never drawn.
    this.heading = this.root.append<HTMLElement>("h1").attr("class", "d3s-sr-only");
    this.canvas = this.root
      .append("canvas")
      .attr("class", "d3s-canvas")
      .attr("aria-hidden", "true")
      .node() as HTMLCanvasElement;
    // The marks layer is also what holds the keyboard focus for "the 3D view itself": W A S D
    // walk while the focus is on it or on a twin inside it (lib/walk/Walk.ts).
    this.marks = layer("d3s-marks")
      .attr("role", "group")
      .attr("tabindex", 0)
      .attr("data-d3s-view", "");
    this.html3d = layer("d3s-html3d");
    this.overlay = layer("d3s-overlay");
    this.controls = layer("d3s-controls");
    this.modal = layer("d3s-modal");
    this.live = layer("d3s-sr-only").attr("aria-live", "polite");

    // Size comes from the scene's own box. The observer only notes the new size; frame() applies
    // it, so the canvas is never resized in the middle of a frame.
    this.sizeObserver = new ResizeObserver(([entry]) => {
      if (!entry) return;
      this.width = entry.contentRect.width;
      this.height = entry.contentRect.height;
      this.resized = true;
    });
    this.sizeObserver.observe(target); // calls back at once with the size
  }

  /** The scene being shown, once show() has resolved. */
  get scene(): Scene | null {
    return this.showing?.scene ?? null;
  }

  /**
   * Loads the scene's space, constructs the scene in it, calls its build(), and starts drawing.
   * Resolves with the scene. If anything fails (no WebGL 2, a file that does not load, an error in
   * the scene's own code), the reason is put on the page and the promise rejects.
   */
  async show<S extends Scene>(SceneClass: SceneClass<S>): Promise<S> {
    if (this.showing) throw new Error("this SceneView is already showing a scene");
    const title = SceneClass.title ?? "3D scene";
    this.heading.text(title);
    this.marks.attr("aria-label", `${title}: the 3D view. The arrow keys walk and turn.`);

    const loading = this.showMessage("Loading…");
    let renderer: Renderer | null = null;
    let scene: S;
    try {
      if (!hasWebGL2()) throw new Error(NO_WEBGL2);
      renderer = new Renderer(this.canvas);
      scene = await this.load(SceneClass, title, renderer, (stage) => loading.setText(stage));
    } catch (error) {
      loading.remove();
      renderer?.dispose();
      this.setPhase("error");
      const noWebGL2 = error instanceof Error && error.message === NO_WEBGL2;
      if (noWebGL2) this.canvas.remove();
      this.showMessage(noWebGL2 ? NO_WEBGL2 : "The scene could not be loaded.", {
        detail: noWebGL2 ? undefined : messageOf(error),
      });
      throw error;
    }

    document.addEventListener("visibilitychange", this.onVisibilityChange, this.listening);
    this.canvas.addEventListener("webglcontextlost", this.onContextLost, this.listening);

    loading.remove();
    this.lastMs = performance.now();
    this.rafId = requestAnimationFrame(this.frame);
    // The scene is drawing behind the start screen by now, so Spark is already choosing splats.
    if (this.options.startScreen !== false) void this.openStartScreen("Start");
    this.setPhase("ready");
    return scene;
  }

  /** Everything that can fail while loading. Sets `this.showing` and returns the built scene. */
  private async load<S extends Scene>(
    SceneClass: SceneClass<S>,
    title: string,
    renderer: Renderer,
    onProgress: (stage: string) => void,
  ): Promise<S> {
    const assets = await SceneAssets.load(SceneClass.manifestUrl, renderer, onProgress);
    const { manifest } = assets;

    // <model href="…"> fetches a file once. The models scene.json lists have arrived already.
    const models = new ModelCache(loadModel, (href) => new URL(href, document.baseURI).href);
    for (const asset of manifest.models) {
      const model = assets.models.get(asset.id);
      if (model) models.add(asset.url, model);
    }

    // The 3D world: real D3 selections operate on this tree. Each node owns one three.js object.
    const rootObject = new Group();
    renderer.scene.add(rootObject);
    const world = new SceneDocument(rootObject, { camera: renderer.camera, models });

    // Anchors become <group> nodes through an ordinary D3 join, so a scene can write
    // this.world.select("#S03-W2"); each node carries its Anchor as its datum.
    world.selection
      .selectAll<d3.BaseType, Anchor>("group.anchor")
      .data(manifest.anchors, (d) => d.id)
      .join("group")
      .attr("id", (d) => d.id)
      .attr("class", (d) => `anchor ${d.type}`)
      .attr("position", (d) => d.position)
      .attr("quaternion", (d) => d.quaternion);

    const walk = new Walk({
      canvas: this.canvas,
      focus: this.marks.node() as HTMLElement,
      view: this.root.node() as HTMLElement,
      keys: window,
      camera: renderer.camera,
      manifest,
    });
    world.walk = walk;
    const camera = world.selection.append<Element>("camera");
    walk.connect(camera);

    // <html> nodes are drawn by the browser, with CSS transforms that follow the same camera.
    const html3d = new CSS3DRenderer({ element: this.html3d.node() as HTMLElement });
    const pointer = new ScenePointer(this.canvas, renderer.camera, world.root, assets.proxy);
    const twins = new Twins({ layer: this.marks, world, walk, cameraNode: camera });

    // What the reader has asked for, and what each choice does.
    const prefers = new Preferences({
      matches: (query) => matchMedia(query).matches,
      storage: storageOrNull(),
    });
    installReducedMotion(() => prefers.reducedMotion);
    const calm = SceneClass.calm ?? DEFAULT_CALM;
    const applyChoices = () => {
      this.root
        .attr("data-contrast", prefers.moreContrast ? "more" : null)
        .attr("data-motion", prefers.reducedMotion ? "reduced" : null);
      renderer.dimScan(prefers.moreContrast ? calm : 0);
      this.drawControls(prefers, walk, camera, manifest.views);
    };
    prefers.on("change.d3s-scene", applyChoices);
    applyChoices();

    // Walking into a named place is said aloud; a sighted reader sees it. The listener has a name
    // of its own, so a scene's walk.on("zone", …) does not replace it.
    walk.on("zone.d3s-announce", (id) => {
      const label = manifest.anchors.find((anchor) => anchor.id === id)?.label;
      if (label) this.announce(`At ${label}`);
    });

    onProgress("Preparing the scene");
    const scene = new SceneClass({
      world: world.selection,
      overlay: this.overlay,
      camera,
      walk,
      prefers,
      assets,
      view: this,
    });
    await scene.build();

    const debug = this.options.debug
      ? new DebugView({ renderer, canvas: this.canvas, assets, walk, overlay: this.overlay })
      : null;
    this.showing = { scene, title, renderer, html3d, world, walk, pointer, twins, prefers, debug };
    return scene;
  }

  // ---- The frame

  private readonly frame = (nowMs: number): void => {
    if (!this.showing) return;
    const { renderer, html3d, world, walk, pointer, twins, debug } = this.showing;
    // Asked for first, so that an exception below (a bad value in a transition, say) costs one
    // frame and an error in the console, not a scene that never draws again.
    this.rafId = requestAnimationFrame(this.frame);
    const dt = Math.min(nowMs - this.lastMs, 100) / 1000;
    this.lastMs = nowMs;

    if (this.resized) {
      renderer.resize(this.width, this.height);
      html3d.setSize(this.width, this.height);
      twins.resize(this.width, this.height);
      world.viewHeight = this.height;
      debug?.resize(this.height);
      this.resized = false;
    }

    // Why: d3 ticks its transitions and timers on its own schedule. Flushing here makes every
    // transition (on 3D nodes, on SVG, on the camera) and every d3.timer current for this frame.
    // It comes before the walk so that a guided move's step counts as this frame's movement.
    d3.timerFlush();
    walk.update(dt); // input → pose → camera; announces move, zone and facing
    pointer.update(); // picking; pointerenter / pointerleave on 3D nodes
    world.update(); // face="camera" and size="screen" nodes follow the camera
    debug?.tick(dt);

    renderer.render();
    html3d.render(renderer.scene, renderer.camera);
    twins.update(); // after drawing, so each twin sits where its mark was just drawn
    debug?.afterRender(nowMs);
  };

  // Do not render while the tab is hidden.
  private readonly onVisibilityChange = (): void => {
    cancelAnimationFrame(this.rafId);
    if (!document.hidden && !this.stopped) {
      this.lastMs = performance.now();
      this.rafId = requestAnimationFrame(this.frame);
    }
  };

  // The GPU process crashed, the driver reset, or the browser reclaimed the context for another
  // tab. Spark keeps its splats in GPU memory and cannot rebuild them, so the only way back is a
  // fresh page.
  private readonly onContextLost = (): void => {
    this.stopped = true;
    cancelAnimationFrame(this.rafId);
    this.showMessage("The 3D view stopped because the browser reset the graphics card.", {
      button: { label: "Reload", onClick: () => window.location.reload() },
    });
  };

  /** Says `text` to screen readers through a polite live region. Scene.announce() ends up here. */
  announce(text: string): void {
    // A live region is read when its text changes, so saying the same thing twice needs a change
    // in between.
    this.live.text("");
    requestAnimationFrame(() => this.live.text(text));
  }

  /** Stops drawing and empties the element the scene was given. */
  dispose(): void {
    this.stopped = true;
    cancelAnimationFrame(this.rafId);
    this.listening.abort();
    this.sizeObserver.disconnect();
    this.showing?.pointer.dispose();
    this.showing?.walk.dispose();
    this.showing?.renderer.dispose();
    this.showing = null;
    this.root
      .classed("d3s-scene", false)
      .attr("data-phase", null)
      .attr("data-contrast", null)
      .attr("data-motion", null)
      .selectChildren()
      .remove();
  }

  // ---- For the browser tests, which cannot look inside a WebGL canvas

  /** Where a world point appears, in CSS pixels from the window's top left: for a mouse move. */
  project(point: Vec3): { x: number; y: number } | null {
    if (!this.showing) return null;
    const ndc = new Vector3(...point).project(this.showing.renderer.camera);
    const box = this.canvas.getBoundingClientRect();
    return {
      x: box.left + ((ndc.x + 1) / 2) * box.width,
      y: box.top + ((1 - ndc.y) / 2) * box.height,
    };
  }

  /** The colour drawn at a world point, [r, g, b] 0–255. */
  pixelAt(point: Vec3): [number, number, number] | null {
    return this.showing?.renderer.pixelAt(point) ?? null;
  }

  // ---- The library's own controls, and the start screen (agents/d3-scene.md §9.1)

  /** The "Accessibility" button, always; the move buttons, when the reader has asked for them. */
  private drawControls(
    prefers: Preferences,
    walk: Walk,
    camera: SceneSelection,
    views: View[],
  ): void {
    this.controls
      .selectAll("button.d3s-settings")
      .data([null])
      .join("button")
      .attr("type", "button")
      .attr("class", "d3s-settings")
      .text("Accessibility")
      .on("click", () => void this.openStartScreen("Continue"));

    if (prefers.moveButtons) this.controls.call(moveButtons(walk, camera, views));
    else this.controls.selectAll(".d3s-move, .d3s-places").remove();
  }

  /**
   * Shows the start screen until the reader leaves it. Meanwhile everything behind it is inert
   * (no focus, no clicks, not read out) and walking is off, so keys pressed in the dialog do not
   * move the scene.
   */
  private async openStartScreen(action: "Start" | "Continue"): Promise<void> {
    if (!this.showing) return;
    const { walk, prefers, title } = this.showing;
    const behind = [this.marks, this.html3d, this.overlay, this.controls];
    const cameFrom = document.activeElement;

    walk.enabled = false;
    for (const layer of behind) layer.attr("inert", "");
    await showStartScreen(this.modal, { title, prefers, action });
    for (const layer of behind) layer.attr("inert", null);
    walk.enabled = true;

    // The first time, the keyboard goes to the 3D view. Afterwards, back to where it came from.
    const back = action === "Continue" && cameFrom instanceof HTMLElement ? cameFrom : null;
    (back ?? this.marks.node())?.focus({ preventScroll: true });
  }

  // ---- Messages: loading and errors. One look for all of them (.d3s-message).

  private showMessage(
    text: string,
    extra: { detail?: string; button?: { label: string; onClick: () => void } } = {},
  ) {
    const message = this.modal.append("div").attr("class", "d3s-message");
    const status = message.append("p").attr("role", "status").text(text);
    if (extra.detail) message.append("p").attr("class", "d3s-detail").text(extra.detail);
    const button = extra.button
      ? message.append("button").attr("type", "button").text(extra.button.label)
      : null;
    if (extra.button) button?.on("click", extra.button.onClick);
    return {
      setText: (value: string) => status.text(value),
      remove: () => message.remove(),
    };
  }

  private setPhase(phase: SceneView["phase"]): void {
    this.phase = phase;
    this.root.attr("data-phase", phase);
  }
}

function hasWebGL2(): boolean {
  try {
    return document.createElement("canvas").getContext("webgl2") !== null;
  } catch {
    return false;
  }
}

/** localStorage, or null where the browser refuses it (some private windows do). */
function storageOrNull(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
