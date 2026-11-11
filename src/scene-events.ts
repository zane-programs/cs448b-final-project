// Picking, and pointer events on scene nodes (docs/architecture.md §3.5).
//
// The browser gives the canvas pointer events. This file works out which scene node is under the
// pointer and dispatches `click`, `pointerenter` and `pointerleave` on scene nodes, so an exhibit
// writes selection.on("click", (event, d) => …) on a 3D mark exactly as it would on an SVG one.

import { type Camera, type Object3D, Raycaster, Vector2 } from "three";
import { type SceneNode as PickedNode, SceneNodeEvent } from "./scene-dom";
import type { SceneNode, Vec3 } from "./types";

/** A press and release further apart than this is a drag (looking around), not a click. */
const CLICK_TRAVEL_PX = 5;

interface Hit {
  node: PickedNode;
  /** World position of the hit. */
  point: Vec3;
}

export function createScenePointer(
  canvas: HTMLCanvasElement,
  camera: Camera,
  root: SceneNode,
  proxy: Object3D | null,
): { update(): void; dispose(): void } {
  const raycaster = new Raycaster();
  const targets = proxy ? [root.object, proxy] : [root.object];

  /** The latest pointer event on the canvas; hover events carry it as `sourceEvent`. */
  let lastEvent: PointerEvent | null = null;
  /** Where the pointer is, in normalized device coordinates; null while it is off the canvas. */
  let pointerAt: Vector2 | null = null;
  let pressedAt: { x: number; y: number } | null = null;
  /** The hovered node and its ancestors, innermost first; empty when nothing is hovered. */
  let hoverPath: PickedNode[] = [];

  // The canvas position is read here, when an event arrives, so that update() reads no layout.
  function track(event: PointerEvent, overCanvas: boolean): void {
    lastEvent = event;
    if (!overCanvas) {
      pointerAt = null;
      return;
    }
    const rect = canvas.getBoundingClientRect();
    pointerAt = new Vector2(
      ((event.clientX - rect.left) / rect.width) * 2 - 1,
      1 - ((event.clientY - rect.top) / rect.height) * 2,
    );
  }

  /**
   * The nearest visible scene node under `at`, or null. The collision proxy is raycast with the
   * nodes and a proxy hit in front means "nothing": a mark behind a counter cannot be picked
   * through it. Splats are never raycast (§2.3 rule 4).
   *
   * Uses the world matrices of the last rendered frame, so picking matches what is on screen.
   */
  function pick(at: Vector2): Hit | null {
    raycaster.setFromCamera(at, camera);
    for (const hit of raycaster.intersectObjects(targets, true)) {
      // A hit on a <mesh> or <model> may be on a child object, so walk up to the owning node.
      let node: PickedNode | null = null;
      let visible = true;
      for (let object: Object3D | null = hit.object; object; object = object.parent) {
        node ??= (object.userData.node as PickedNode | undefined) ?? null;
        visible &&= object.visible;
      }
      if (!node) return null; // the proxy
      if (visible) return { node, point: hit.point.toArray() };
    }
    return null;
  }

  // DOM semantics: pointerleave and pointerenter fire on every node left or entered, ancestors
  // included, and do not bubble.
  function hover(hit: Hit | null): void {
    if ((hit?.node ?? null) === (hoverPath[0] ?? null)) return;
    const left = hoverPath;
    const entered: PickedNode[] = [];
    for (let node = hit?.node ?? null; node; node = node.parentNode) entered.push(node);
    hoverPath = entered;
    canvas.style.cursor = entered.some((node) => node.hasListeners()) ? "pointer" : "";

    const init = { point: hit?.point, sourceEvent: lastEvent ?? undefined };
    for (const node of left) {
      if (!entered.includes(node)) node.dispatchEvent(new SceneNodeEvent("pointerleave", init));
    }
    for (const node of [...entered].reverse()) {
      if (!left.includes(node)) node.dispatchEvent(new SceneNodeEvent("pointerenter", init));
    }
  }

  function onPointerMove(event: PointerEvent): void {
    track(event, true);
  }

  function onPointerLeave(event: PointerEvent): void {
    track(event, false);
  }

  function onPointerDown(event: PointerEvent): void {
    track(event, true);
    pressedAt = event.button === 0 ? { x: event.clientX, y: event.clientY } : null;
  }

  // `click` is dispatched here, inside the browser's own event, so d3.pointer(event) in a click
  // listener can still read the canvas from the source event.
  function onPointerUp(event: PointerEvent): void {
    track(event, true);
    const press = pressedAt;
    pressedAt = null;
    if (!press || !pointerAt) return;
    if (Math.hypot(event.clientX - press.x, event.clientY - press.y) >= CLICK_TRAVEL_PX) return;
    const hit = pick(pointerAt);
    hit?.node.dispatchEvent(
      new SceneNodeEvent("click", { bubbles: true, point: hit.point, sourceEvent: event }),
    );
  }

  canvas.addEventListener("pointermove", onPointerMove);
  canvas.addEventListener("pointerleave", onPointerLeave);
  canvas.addEventListener("pointerdown", onPointerDown);
  canvas.addEventListener("pointerup", onPointerUp);
  proxy?.updateMatrixWorld(true); // it may not be in the rendered scene, which would keep it current

  return {
    /** Once per frame: re-pick under the pointer, because marks move even when it does not. */
    update() {
      // Nothing to do before the first pointer event; and a drag in progress keeps the hover.
      if (lastEvent?.buttons !== 0) return;
      hover(pointerAt ? pick(pointerAt) : null);
    },
    dispose() {
      canvas.removeEventListener("pointermove", onPointerMove);
      canvas.removeEventListener("pointerleave", onPointerLeave);
      canvas.removeEventListener("pointerdown", onPointerDown);
      canvas.removeEventListener("pointerup", onPointerUp);
      canvas.style.cursor = "";
    },
  };
}
