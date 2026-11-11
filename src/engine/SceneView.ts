// One 3D view in one box on the page: the canvas, the renderer, the overlay, the loading and
// "enter" panels, and the frame loop. Everything that happens per frame is called from frame(),
// in order, by name.
//
//   const view = new SceneView(parent);         // appends <div class="scene-view"> to `parent`
//   const room = await view.show(DemoRoom);     // loads the space, constructs the scene in it
//
// What a reader sees, in order: a loading panel that reports progress, then the scene behind an
// "enter" button. If loading fails, or the browser has no WebGL 2, a panel saying so instead. If
// the browser takes the GPU away later (the WebGL context is lost), a panel with a Reload button:
// nothing is restored.
//
// The view is sized by its parent's box and never by the window, so a page can hold several.

import "../styles/base.css";
import * as d3 from "d3";
import { Group, Vector3 } from "three";
import type { AnySelection } from "../elements/BaseElement";
import type { Anchor, Vec3 } from "../scenegraph/Manifest";
import { SceneAssets } from "../scenegraph/SceneAssets";
import { SceneDocument } from "../scenegraph/SceneDocument";
import { ScenePointer } from "../scenegraph/ScenePointer";
import type { Scene, SceneClass } from "../scenes/Scene";
import { Data } from "./Data";
import { DebugView } from "./DebugView";
import { Navigation } from "./Navigation";
import { type HtmlSelection, Overlay } from "./Overlay";
import { Renderer } from "./Renderer";
import { installReducedMotion } from "./reduced-motion";

export interface SceneViewOptions {
  /** Focus the canvas after "enter". Use when the view fills the window. */
  autofocus?: boolean;
  /**
   * Whether the loaded scene waits behind a panel that names the controls and has an "Enter"
   * button. Default true. Turn it off where the page around the view does that job, as in an
   * article that shows the scene while the reader scrolls; a click on the scene still focuses it.
   */
  enterPanel?: boolean;
  /** Draw the debug view over the scene (anchors, floor plan, the pick tool). */
  debug?: boolean;
}

/** What exists once a scene is showing. */
interface Showing {
  scene: Scene;
  renderer: Renderer;
  nav: Navigation;
  pointer: ScenePointer;
  debug: DebugView | null;
}

const NO_WEBGL2 =
  "This site draws a 3D scan of a dining hall with WebGL 2, which this browser does not " +
  "provide. A recent Chrome, Edge, Firefox or Safari on a computer or a recent iPhone will show it.";

export class SceneView {
  /** The <div> this view owns; it fills the parent it was given. */
  readonly root: HtmlSelection;
  /** "loading" until show() has finished one way or the other. Also the root's `data-phase`. */
  phase: "loading" | "ready" | "error" = "loading";

  private readonly options: SceneViewOptions;
  private readonly canvas: HTMLCanvasElement;
  private readonly overlay: Overlay;
  private showing: Showing | null = null;

  private readonly sizeObserver: ResizeObserver;
  private width = 0;
  private height = 0;
  private resized = false;
  private readonly listening = new AbortController();
  private lastMs = 0;
  private rafId = 0;
  private stopped = false; // for good: the context was lost, or dispose() was called
  /** True while a control inside this view holds the keyboard that the canvas had. */
  private keyboardLent = false;

  constructor(parent: AnySelection, options: SceneViewOptions = {}) {
    this.options = options;
    this.root = parent
      .append<HTMLElement>("div")
      .attr("class", "scene-view")
      .attr("data-phase", this.phase);
    this.canvas = this.root
      .append("canvas")
      .attr("class", "scene-canvas")
      .attr("tabindex", 0) // focusable: input is only taken while the canvas has focus
      .node() as HTMLCanvasElement;
    this.overlay = new Overlay(this.root.node() as HTMLElement);
    this.canvas.addEventListener("focusout", this.onCanvasFocusOut, this.listening);
    this.root.on("click", this.onClickInView);

    // Size always comes from the view's own box, never from the window. The observer only notes
    // the new size; frame() applies it, so the canvas is never resized in the middle of a frame.
    this.sizeObserver = new ResizeObserver(([entry]) => {
      if (!entry) return;
      this.width = entry.contentRect.width;
      this.height = entry.contentRect.height;
      this.resized = true;
    });
    this.sizeObserver.observe(this.root.node() as HTMLElement); // calls back at once with the size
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
    const loading = this.showPanel("Loading…");
    let renderer: Renderer | null = null;
    let scene: S;
    try {
      if (!hasWebGL2()) throw new Error(NO_WEBGL2);
      renderer = new Renderer(this.canvas);
      scene = await this.load(SceneClass, renderer, (stage) => loading.setText(stage));
    } catch (error) {
      loading.remove();
      renderer?.dispose();
      this.setPhase("error");
      const noWebGL2 = error instanceof Error && error.message === NO_WEBGL2;
      if (noWebGL2) this.canvas.remove();
      this.showPanel(noWebGL2 ? NO_WEBGL2 : "The scene could not be loaded.", {
        detail: noWebGL2 ? undefined : messageOf(error),
      });
      throw error;
    }

    document.addEventListener("visibilitychange", this.onVisibilityChange, this.listening);
    this.canvas.addEventListener("webglcontextlost", this.onContextLost, this.listening);

    this.setPhase("ready");
    loading.remove();
    this.lastMs = performance.now();
    this.rafId = requestAnimationFrame(this.frame);

    if (this.options.enterPanel === false) return scene;

    // The scene is drawing behind the "enter" panel by now, so Spark is already choosing splats.
    const enter = this.showPanel("Walk with W A S D or the arrow keys; drag to look around.", {
      button: {
        label: "Enter",
        onClick: () => {
          enter.remove();
          if (this.options.autofocus) this.canvas.focus({ preventScroll: true });
        },
      },
    });
    // When the view fills the window, Enter or Space starts at once. Inside a longer page, taking
    // focus would scroll the page to the view, so it waits to be clicked.
    if (this.options.autofocus) enter.button?.focus({ preventScroll: true });
    return scene;
  }

  /** Everything that can fail while loading. Sets `this.showing` and returns the built scene. */
  private async load<S extends Scene>(
    SceneClass: SceneClass<S>,
    renderer: Renderer,
    onProgress: (stage: string) => void,
  ): Promise<S> {
    const assets = await SceneAssets.load(SceneClass.manifestUrl, renderer, onProgress);

    // The scene graph: real D3 selections operate on this tree. Each node owns one three.js object.
    const rootObject = new Group();
    renderer.scene.add(rootObject);
    const graph = new SceneDocument(rootObject, assets.models);

    // Anchors become <group> nodes through an ordinary D3 join, so a scene can write
    // this.anchor("S03-W2"), which is graph.select("#S03-W2"); each node carries its Anchor.
    graph.selection
      .selectAll<d3.BaseType, Anchor>("group.anchor")
      .data(assets.manifest.anchors, (d) => d.id)
      .join("group")
      .attr("id", (d) => d.id)
      .attr("class", (d) => `anchor ${d.type}`)
      .attr("position", (d) => d.position)
      .attr("quaternion", (d) => d.quaternion);

    const nav = new Navigation(this.canvas, renderer.camera, assets.manifest);
    const pointer = new ScenePointer(this.canvas, renderer.camera, graph.root, assets.proxy);
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
    installReducedMotion(() => reducedMotion.matches);

    onProgress("Preparing the scene");
    const scene = new SceneClass({
      graph: graph.selection,
      assets,
      overlay: this.overlay,
      nav,
      data: new Data(new URL("data/", document.baseURI).href),
    });
    await scene.build();

    const debug = this.options.debug
      ? new DebugView({ renderer, canvas: this.canvas, assets, nav, overlay: this.overlay })
      : null;
    this.showing = { scene, renderer, nav, pointer, debug };
    return scene;
  }

  // ---- The frame

  private readonly frame = (nowMs: number): void => {
    if (!this.showing) return;
    const { scene, renderer, nav, pointer, debug } = this.showing;
    // Asked for first, so that an exception below (a bad value in a transition, say) costs one
    // frame and an error in the console, not a scene that never draws again.
    this.rafId = requestAnimationFrame(this.frame);
    const dt = Math.min(nowMs - this.lastMs, 100) / 1000;
    this.lastMs = nowMs;

    if (this.resized) {
      renderer.resize(this.width, this.height);
      this.resized = false;
    }
    nav.update(dt); // input → pose → camera; announces zone and focus
    pointer.update(); // picking; pointerenter / pointerleave on scene nodes
    scene.tick(dt); // the scene's own per-frame work, if it has any
    debug?.tick(dt);

    // Why: d3 ticks its transitions on its own schedule. Flushing here makes every transition,
    // on scene nodes and on SVG alike, current for this frame before we draw it.
    d3.timerFlush();
    renderer.render();
    this.overlay.update(renderer.camera); // move the labels that follow points in the room
  };

  // A click on a button in a panel takes the keyboard from the canvas, and walking with it. These
  // two hand it back once the click has been dealt with. Only a click made with a pointer counts
  // (someone tabbing through the controls keeps their place), and only if the canvas had the
  // keyboard just before, so that a view nobody has entered does not take the page's keys.
  private readonly onCanvasFocusOut = (event: FocusEvent): void => {
    const to = event.relatedTarget;
    this.keyboardLent = to instanceof HTMLElement && this.root.node()?.contains(to) === true;
  };

  private readonly onClickInView = (event: MouseEvent): void => {
    if (!this.keyboardLent || event.detail === 0) return;
    this.keyboardLent = false;
    // A text field or a menu needs the keyboard itself; it gives it back when the reader clicks
    // the scene.
    const target = event.target;
    if (target instanceof Element && target.closest("input, textarea, select, [contenteditable]")) {
      return;
    }
    this.canvas.focus({ preventScroll: true });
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
    this.showPanel("The 3D view stopped because the browser reset the graphics card.", {
      button: { label: "Reload", onClick: () => window.location.reload() },
    });
  };

  /** Stops drawing and takes the view off the page. */
  dispose(): void {
    this.stopped = true;
    cancelAnimationFrame(this.rafId);
    this.listening.abort();
    this.sizeObserver.disconnect();
    this.showing?.pointer.dispose();
    this.showing?.nav.dispose();
    this.showing?.renderer.dispose();
    this.showing = null;
    this.overlay.dispose();
    this.root.remove();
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

  // ---- Panels: loading, "enter", errors. One look for all of them (base.css, .scene-panel).

  private showPanel(
    text: string,
    extra: { detail?: string; button?: { label: string; onClick: () => void } } = {},
  ) {
    const panel = d3.select(this.overlay.modal).append("div").attr("class", "scene-panel");
    const message = panel.append("p").attr("role", "status").text(text);
    if (extra.detail) panel.append("p").attr("class", "scene-detail").text(extra.detail);
    const button = extra.button
      ? panel.append("button").attr("type", "button").text(extra.button.label)
      : null;
    if (extra.button) button?.on("click", extra.button.onClick);
    return {
      button: button?.node() ?? null,
      setText: (value: string) => message.text(value),
      remove: () => panel.remove(),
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

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
