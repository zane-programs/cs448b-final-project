// mount() builds the pieces and owns the frame loop. Everything that happens per frame is called
// from frame(), below, in order, by name (docs/architecture.md §4.3).
//
// What a reader sees, in order: whatever the host page put in the container (replaced at once),
// a loading panel that reports progress, then the scene behind an "enter" button. If loading
// fails, an error panel instead. If the browser takes the GPU away later (the WebGL context is
// lost), a panel with a Reload button: nothing is restored (§9).

import "./styles/base.css";
import { SparkRenderer, SplatMesh } from "@sparkjsdev/spark";
import * as d3 from "d3";
import { Group, type PerspectiveCamera, type Scene, Vector3, type WebGLRenderer } from "three";
import { createData } from "./data";
import { installDebug } from "./debug";
import { createNav } from "./nav";
import { createOverlay } from "./overlay";
import { installReducedMotion } from "./reduced-motion";
import { createRenderer, pixelAt } from "./renderer";
import { createSceneDocument } from "./scene-dom";
import { createScenePointer } from "./scene-events";
import { loadScene } from "./scene-loader";
import { createState, initialState } from "./state";
import type { Anchor, App, Exhibit, ExhibitContext, MountOptions, Nav, State, Vec3 } from "./types";

export async function mount(container: HTMLElement, options: MountOptions): Promise<App> {
  container.replaceChildren(); // the host page's static "loading" markup, if it has any
  container.classList.add("app-container");
  const canvas = document.createElement("canvas");
  canvas.className = "app-canvas";
  canvas.tabIndex = 0; // focusable: input is only taken while the canvas has focus (§4.4)
  container.append(canvas);

  const state = createState(initialState());
  const { renderer, scene, camera, resize } = createRenderer(canvas);
  const overlay = createOverlay(container);
  // Loading, "enter" and error panels go in the overlay's top layer, above the labels and panels.
  const panels = container.querySelector<HTMLElement>(".ov-modal") ?? container;

  // Size always comes from the container, never from the window.
  let resized = true;
  const observer = new ResizeObserver(() => {
    resize(container.clientWidth, container.clientHeight);
    resized = true;
  });
  observer.observe(container);

  const testHooks = options.test ? createTestHooks(state, canvas, camera, renderer, scene) : null;
  if (testHooks) Object.assign(window, { __app: testHooks });

  // ---- Loading. Everything that can fail while loading happens inside build().

  const loading = showPanel(panels, "Loading…");
  async function build() {
    const loaded = await loadScene(options.sceneUrl, scene, (stage) => loading.setText(stage));
    const { manifest } = loaded;

    // The scene DOM: real D3 selections operate on this tree. Each node owns one three.js object.
    const rootObject = new Group();
    scene.add(rootObject);
    const sceneDom = createSceneDocument(rootObject, loaded.models);

    // Anchors become <group> nodes through an ordinary D3 join, so exhibits can write
    // ctx.scene.select("#S03-W2") or ctx.scene.selectAll(".tray_well"); each carries its Anchor.
    sceneDom.scene
      .selectAll<d3.BaseType, Anchor>("group.anchor")
      .data(manifest.anchors, (d) => d.id)
      .join("group")
      .attr("id", (d) => d.id)
      .attr("class", (d) => `anchor ${d.type}`)
      .attr("position", (d) => d.position)
      .attr("quaternion", (d) => d.quaternion);

    const nav = createNav(canvas, camera, manifest, state);
    const pointer = createScenePointer(canvas, camera, sceneDom.root, loaded.proxy);
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
    installReducedMotion(() => reducedMotion.matches);

    const ctx: ExhibitContext = {
      scene: sceneDom.scene,
      manifest,
      state,
      overlay,
      nav,
      data: createData(new URL("data/", document.baseURI).href),
      setCutout: loaded.setCutout,
    };
    loading.setText("Preparing the exhibits");
    const exhibits: Exhibit[] = [];
    for (const factory of options.exhibits) exhibits.push(await factory(ctx));

    // The debug view runs as one more exhibit, so that frame() keeps its readout current.
    if (options.debug) {
      exhibits.push(
        installDebug({ scene, camera, canvas, manifest, proxy: loaded.proxy, nav, overlay }),
      );
    }
    return { nav, pointer, exhibits };
  }

  let built: Awaited<ReturnType<typeof build>>;
  try {
    built = await build();
  } catch (error) {
    loading.remove();
    observer.disconnect();
    renderer.dispose();
    state.set({ phase: "error" });
    showPanel(panels, "The scene could not be loaded.", { detail: messageOf(error) });
    throw error;
  }
  const { nav, pointer, exhibits } = built;
  if (testHooks) testHooks.nav = nav;

  // ---- The frame loop

  let lastMs = performance.now();
  let rafId = 0;
  let stopped = false; // for good: the context was lost, or dispose() was called

  function frame(nowMs: number) {
    // Asked for first, so that an exception below (a bad value in a transition, say) costs one
    // frame and an error in the console, not a scene that never draws again.
    rafId = requestAnimationFrame(frame);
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
  }

  // Do not render while the tab is hidden.
  function onVisibilityChange() {
    cancelAnimationFrame(rafId);
    if (!document.hidden && !stopped) {
      lastMs = performance.now();
      rafId = requestAnimationFrame(frame);
    }
  }

  // The GPU process crashed, the driver reset, or the browser reclaimed the context for another
  // tab. Spark keeps its splats in GPU memory and cannot rebuild them, so the only way back is a
  // fresh page.
  function onContextLost() {
    stopped = true;
    cancelAnimationFrame(rafId);
    showPanel(panels, "The 3D view stopped because the browser reset the graphics card.", {
      button: { label: "Reload", onClick: () => window.location.reload() },
    });
  }

  const listening = new AbortController();
  document.addEventListener("visibilitychange", onVisibilityChange, listening);
  canvas.addEventListener("webglcontextlost", onContextLost, listening);

  state.set({ phase: "ready" });
  loading.remove();
  rafId = requestAnimationFrame(frame);

  // The scene is drawing behind the "enter" panel by now, so Spark is already choosing splats.
  const enter = showPanel(panels, "Walk with W A S D or the arrow keys; drag to look around.", {
    button: {
      label: "Enter",
      onClick: () => {
        enter.remove();
        if (options.autofocus) canvas.focus({ preventScroll: true });
      },
    },
  });
  // On a page of its own, Enter or Space starts at once. Embedded in a longer page, taking focus
  // would scroll the page to the scene, so it waits to be clicked.
  if (options.autofocus) enter.button?.focus({ preventScroll: true });

  const app: App = {
    state,
    nav,
    dispose() {
      stopped = true;
      cancelAnimationFrame(rafId);
      listening.abort();
      observer.disconnect();
      pointer.dispose();
      nav.dispose();
      overlay.dispose();
      scene.traverse((object) => {
        if (object instanceof SplatMesh || object instanceof SparkRenderer) object.dispose();
      });
      renderer.dispose();
      // Browsers allow only a few live WebGL contexts per page; give this one back now rather
      // than whenever the garbage collector gets to it.
      renderer.forceContextLoss();
      canvas.remove();
      container.classList.remove("app-container");
    },
  };
  return app;
}

// ---- Panels: loading, "enter", errors. One look for all of them (base.css, .app-panel).

function showPanel(
  parent: HTMLElement,
  text: string,
  extra: { detail?: string; button?: { label: string; onClick: () => void } } = {},
) {
  const panel = d3.select(parent).append("div").attr("class", "app-panel");
  const message = panel.append("p").attr("role", "status").text(text);
  if (extra.detail) panel.append("p").attr("class", "app-detail").text(extra.detail);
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

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

// ---- window.__app, for the browser smoke tests only (§11; mount({ test: true }))

export type TestHooks = ReturnType<typeof createTestHooks>;

function createTestHooks(
  state: State,
  canvas: HTMLCanvasElement,
  camera: PerspectiveCamera,
  renderer: WebGLRenderer,
  scene: Scene,
) {
  return {
    state,
    /** Set once the scene has loaded. */
    nav: null as Nav | null,
    /** Where a world point appears, in CSS pixels from the viewport's top left: for page.mouse. */
    project(point: Vec3): { x: number; y: number } {
      const ndc = new Vector3(...point).project(camera);
      const box = canvas.getBoundingClientRect();
      return {
        x: box.left + ((ndc.x + 1) / 2) * box.width,
        y: box.top + ((1 - ndc.y) / 2) * box.height,
      };
    },
    /** The colour drawn at a world point, [r, g, b]. */
    pixelAt: (point: Vec3) => pixelAt(renderer, scene, camera, point),
  };
}
