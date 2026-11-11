// mount() builds the pieces and owns the frame loop. Everything that happens per frame is called
// from frame(), below, in order, by name (docs/architecture.md §4.3).
//
// Skeleton status: the wiring and frame() are final in shape; Lane A fills in loading progress,
// the "enter" button, autofocus and the error panels.

import * as d3 from "d3";
import { Group } from "three";
import { createData } from "./data";
import { installDebug } from "./debug";
import { createNav } from "./nav";
import { createOverlay } from "./overlay";
import { installReducedMotion } from "./reduced-motion";
import { createRenderer } from "./renderer";
import { createSceneDocument } from "./scene-dom";
import { createScenePointer } from "./scene-events";
import { loadScene } from "./scene-loader";
import { createState, initialState } from "./state";
import type { Anchor, App, Exhibit, ExhibitContext, MountOptions } from "./types";

export async function mount(container: HTMLElement, options: MountOptions): Promise<App> {
  const canvas = document.createElement("canvas");
  canvas.tabIndex = 0; // focusable: input is only taken while the canvas has focus (§4.4)
  container.append(canvas);

  const state = createState(initialState());
  const { renderer, scene, camera, resize } = createRenderer(canvas);
  const overlay = createOverlay(container);
  const loaded = await loadScene(options.sceneUrl, scene, () => {});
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
  const exhibits: Exhibit[] = [];
  for (const factory of options.exhibits) exhibits.push(await factory(ctx));

  if (options.debug) {
    installDebug({ scene, root: sceneDom.root, manifest, proxy: loaded.proxy, nav, overlay });
  }

  // Size always comes from the container, never from the window.
  let resized = true;
  const observer = new ResizeObserver(() => {
    resize(container.clientWidth, container.clientHeight);
    resized = true;
  });
  observer.observe(container);

  let lastMs = performance.now();
  let rafId = 0;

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

  // Do not render while the tab is hidden.
  function onVisibilityChange() {
    cancelAnimationFrame(rafId);
    if (!document.hidden) {
      lastMs = performance.now();
      rafId = requestAnimationFrame(frame);
    }
  }
  document.addEventListener("visibilitychange", onVisibilityChange);

  state.set({ phase: "ready" });
  rafId = requestAnimationFrame(frame);

  const app: App = {
    state,
    nav,
    dispose() {
      cancelAnimationFrame(rafId);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      observer.disconnect();
      pointer.dispose();
      nav.dispose();
      overlay.dispose();
      renderer.dispose();
      canvas.remove();
    },
  };
  if (options.test) Object.assign(window, { __app: app });
  return app;
}
