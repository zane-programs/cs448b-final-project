// Picking, and pointer events on scene nodes (agents/web-app-spec.md §3.5).
//
// The browser gives the canvas pointer events. This file works out which scene node is under the
// pointer and dispatches `click`, `pointerenter` and `pointerleave` on scene nodes, so an element
// writes selection.on("click", (event, d) => …) on a 3D mark exactly as it would on an SVG one.

import { type Camera, type Object3D, Raycaster, Vector2 } from "three";
import type { Vec3 } from "../render/Manifest";
import { SceneEvent } from "./SceneEvent";
import type { SceneNode } from "./SceneNode";

/** A press and release further apart than this is a drag (looking around), not a click. */
const CLICK_TRAVEL_PX = 5;

interface Hit {
  node: SceneNode;
  /** World position of the hit. */
  point: Vec3;
}

export class ScenePointer {
  private readonly canvas: HTMLCanvasElement;
  private readonly camera: Camera;
  private readonly raycaster = new Raycaster();
  private readonly targets: Object3D[];

  /** The latest pointer event on the canvas; hover events carry it as `sourceEvent`. */
  private lastEvent: PointerEvent | null = null;
  /** Where the pointer is, in normalized device coordinates; null while it is off the canvas. */
  private pointerAt: Vector2 | null = null;
  private pressedAt: { x: number; y: number } | null = null;
  /** The hovered node and its ancestors, innermost first; empty when nothing is hovered. */
  private hoverPath: SceneNode[] = [];

  constructor(canvas: HTMLCanvasElement, camera: Camera, root: SceneNode, proxy: Object3D | null) {
    this.canvas = canvas;
    this.camera = camera;
    this.targets = proxy ? [root.object, proxy] : [root.object];

    canvas.addEventListener("pointermove", this.onPointerMove);
    canvas.addEventListener("pointerleave", this.onPointerLeave);
    canvas.addEventListener("pointerdown", this.onPointerDown);
    canvas.addEventListener("pointerup", this.onPointerUp);
    proxy?.updateMatrixWorld(true); // it may not be in the rendered scene, which would keep it current
  }

  /** Once per frame: re-pick under the pointer, because marks move even when it does not. */
  update(): void {
    // Nothing to do before the first pointer event; and a drag in progress keeps the hover.
    if (this.lastEvent?.buttons !== 0) return;
    this.hover(this.pointerAt ? this.pick(this.pointerAt) : null);
  }

  dispose(): void {
    this.canvas.removeEventListener("pointermove", this.onPointerMove);
    this.canvas.removeEventListener("pointerleave", this.onPointerLeave);
    this.canvas.removeEventListener("pointerdown", this.onPointerDown);
    this.canvas.removeEventListener("pointerup", this.onPointerUp);
    this.canvas.style.cursor = "";
  }

  // The canvas position is read here, when an event arrives, so that update() reads no layout.
  private track(event: PointerEvent, overCanvas: boolean): void {
    this.lastEvent = event;
    if (!overCanvas) {
      this.pointerAt = null;
      return;
    }
    const rect = this.canvas.getBoundingClientRect();
    this.pointerAt = new Vector2(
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
  private pick(at: Vector2): Hit | null {
    this.raycaster.setFromCamera(at, this.camera);
    for (const hit of this.raycaster.intersectObjects(this.targets, true)) {
      // A hit on a <mesh> or <model> may be on a child object, so walk up to the owning node.
      let node: SceneNode | null = null;
      let visible = true;
      for (let object: Object3D | null = hit.object; object; object = object.parent) {
        node ??= (object.userData.node as SceneNode | undefined) ?? null;
        visible &&= object.visible;
      }
      if (!node) return null; // the proxy
      if (visible) return { node, point: hit.point.toArray() };
    }
    return null;
  }

  // DOM semantics: pointerleave and pointerenter fire on every node left or entered, ancestors
  // included, and do not bubble.
  private hover(hit: Hit | null): void {
    if ((hit?.node ?? null) === (this.hoverPath[0] ?? null)) return;
    const left = this.hoverPath;
    const entered: SceneNode[] = [];
    for (let node = hit?.node ?? null; node; node = node.parentNode) entered.push(node);
    this.hoverPath = entered;
    this.canvas.style.cursor = entered.some((node) => node.hasListeners()) ? "pointer" : "";

    const init = { point: hit?.point, sourceEvent: this.lastEvent ?? undefined };
    for (const node of left) {
      if (!entered.includes(node)) node.dispatchEvent(new SceneEvent("pointerleave", init));
    }
    for (const node of [...entered].reverse()) {
      if (!left.includes(node)) node.dispatchEvent(new SceneEvent("pointerenter", init));
    }
  }

  private readonly onPointerMove = (event: PointerEvent) => {
    this.track(event, true);
  };

  private readonly onPointerLeave = (event: PointerEvent) => {
    this.track(event, false);
  };

  private readonly onPointerDown = (event: PointerEvent) => {
    this.track(event, true);
    this.pressedAt = event.button === 0 ? { x: event.clientX, y: event.clientY } : null;
  };

  // `click` is dispatched here, inside the browser's own event, so d3.pointer(event) in a click
  // listener can still read the canvas from the source event.
  private readonly onPointerUp = (event: PointerEvent) => {
    this.track(event, true);
    const press = this.pressedAt;
    this.pressedAt = null;
    if (!press || !this.pointerAt) return;
    if (Math.hypot(event.clientX - press.x, event.clientY - press.y) >= CLICK_TRAVEL_PX) return;
    const hit = this.pick(this.pointerAt);
    hit?.node.dispatchEvent(
      new SceneEvent("click", { bubbles: true, point: hit.point, sourceEvent: event }),
    );
  };
}
