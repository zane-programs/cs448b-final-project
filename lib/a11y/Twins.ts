// The twins of the 3D marks, on the page (agents/d3-scene.md §9.2).
//
// twin-tree.ts decides which 3D nodes get a twin and what each one says. This file keeps one
// invisible <div> per twin inside a layer over the canvas, and each frame moves every twin to
// where its mark appears. That gives the keyboard and screen readers what a mouse already has:
//
//   Tab reaches a mark, and the focus ring is drawn around it in the view
//   Enter or Space on a button twin               "click" on the 3D node
//   the twin gains or loses the focus             "focus" or "blur" on the 3D node
//
// so a scene that writes .on("pointerenter focus", …) and .on("click", …) serves both.
//
// Twins let the mouse through (pointer-events: none), so a mouse still clicks the mark itself.

import * as d3 from "d3";
import { Box3, type PerspectiveCamera, Vector3 } from "three";
import type { HtmlSelection } from "../Scene";
import type { Walk } from "../walk/Walk";
import type { SceneDocument } from "../world/SceneDocument";
import { SceneEvent } from "../world/SceneEvent";
import type { SceneNode, SceneSelection } from "../world/SceneNode";
import { type Twin, twinsOf, unnamed } from "./twin-tree";

type NodeTwin = Twin<SceneNode>;

/** How long the camera takes to turn to a mark that got the focus while out of view. */
const TURN_MS = 400;

const box = new Box3();
const corner = new Vector3();
const centre = new Vector3();

export class Twins {
  private readonly layer: HtmlSelection;
  private readonly world: SceneDocument;
  private readonly camera: PerspectiveCamera;
  private readonly walk: Walk;
  private readonly cameraNode: SceneSelection;

  /** The revision of the 3D tree the twins were last built from. */
  private builtFrom = -1;
  /** The twins that stand for one mark (not for a group), with their elements, for placing. */
  private marks: { twin: NodeTwin; element: HTMLElement }[] = [];
  private width = 0;
  private height = 0;
  // A stable key for each node, so that a rebuilt twin keeps its element (and the focus on it).
  private readonly keys = new WeakMap<SceneNode, number>();
  private nextKey = 0;
  private readonly warned = new WeakSet<SceneNode>();

  constructor(parts: {
    /** The element the twins go in: it covers the view, above the canvas. */
    layer: HtmlSelection;
    world: SceneDocument;
    walk: Walk;
    /** The <camera> node, to turn toward a mark that got the focus out of view. */
    cameraNode: SceneSelection;
  }) {
    this.layer = parts.layer;
    this.world = parts.world;
    this.camera = parts.world.camera;
    this.walk = parts.walk;
    this.cameraNode = parts.cameraNode;
  }

  /** The view changed size (CSS pixels). */
  resize(width: number, height: number): void {
    this.width = width;
    this.height = height;
  }

  /** Once per frame: rebuild the twins if the 3D tree changed, then put each where its mark is. */
  update(): void {
    if (this.world.revision !== this.builtFrom) {
      this.builtFrom = this.world.revision;
      const twins = twinsOf(this.world.root.children);
      this.mirror(this.layer, twins);
      this.marks = [];
      this.layer.selectAll<HTMLElement, NodeTwin>(".d3s-twin").each((twin, i, elements) => {
        const element = elements[i];
        if (element && twin.children.length === 0) this.marks.push({ twin, element });
      });
      this.warnAboutUnnamed(twins);
    }
    for (const { twin, element } of this.marks) this.place(twin.node, element);
  }

  /** Makes the children of `parent` match `twins`, with an ordinary D3 join, level by level. */
  private mirror(parent: HtmlSelection, twins: NodeTwin[]): void {
    parent
      .selectChildren<HTMLElement, NodeTwin>("div")
      .data(twins, (twin) => this.keyOf(twin.node))
      .join("div")
      .attr("class", (twin) => (twin.children.length > 0 ? "d3s-twin d3s-twin-group" : "d3s-twin"))
      .attr("role", (twin) => (twin.role === "none" ? null : twin.role))
      .attr("aria-label", (twin) => twin.label)
      .attr("tabindex", (twin) => (twin.focusable ? 0 : null))
      .on("focus", (_event, twin) => this.focused(twin))
      .on("blur", (_event, twin) => twin.node.dispatchEvent(new SceneEvent("blur")))
      .on("click", (event: MouseEvent, twin) => {
        // A screen reader "activates" an element by sending it a click. Stopped here, because the
        // 3D event below already visits the node's ancestors, as a click in the DOM would.
        event.stopPropagation();
        twin.node.dispatchEvent(new SceneEvent("click", { bubbles: true, sourceEvent: event }));
      })
      .on("keydown", (event: KeyboardEvent, twin) => {
        // A <div role="button"> gets no click from the keyboard by itself, as a <button> would.
        if (twin.role !== "button" || (event.key !== "Enter" && event.key !== " ")) return;
        event.preventDefault(); // Space would otherwise scroll
        event.stopPropagation();
        twin.node.dispatchEvent(new SceneEvent("click", { bubbles: true, sourceEvent: event }));
      })
      .each((twin, i, elements) => {
        const element = d3.select<HTMLElement, NodeTwin>(elements[i] as HTMLElement);
        if (twin.children.length > 0)
          this.mirror(element as unknown as HtmlSelection, twin.children);
        else element.text(twin.text ?? "");
      });
  }

  private keyOf(node: SceneNode): number {
    let key = this.keys.get(node);
    if (key === undefined) {
      key = this.nextKey++;
      this.keys.set(node, key);
    }
    return key;
  }

  /** A twin took the focus: tell the node, and bring the mark into view if it is not. */
  private focused(twin: NodeTwin): void {
    twin.node.dispatchEvent(new SceneEvent("focus"));
    box.setFromObject(twin.node.object).getCenter(centre);
    if (this.walk.sees([centre.x, centre.y, centre.z])) return;

    // Stay where we are and turn to face it. At yaw 0 the reader looks along -Z, and a positive
    // yaw turns to the left, toward -X.
    const pose = this.walk.pose();
    const dx = centre.x - pose.x;
    const dz = centre.z - pose.z;
    const dy = centre.y - this.camera.position.y;
    this.cameraNode
      .transition()
      .duration(TURN_MS)
      .call(this.walk.to, {
        x: pose.x,
        z: pose.z,
        yaw: Math.atan2(-dx, -dz),
        pitch: Math.atan2(dy, Math.hypot(dx, dz)),
      });
  }

  /**
   * Puts a twin over its mark: the rectangle on screen that holds the mark's bounding box. A mark
   * that is out of view keeps a twin (so that Tab can still reach it, which turns the camera to
   * it), parked as a dot in the middle of the view.
   */
  private place(node: SceneNode, element: HTMLElement): void {
    box.setFromObject(node.object);
    let left = Number.POSITIVE_INFINITY;
    let top = Number.POSITIVE_INFINITY;
    let right = Number.NEGATIVE_INFINITY;
    let bottom = Number.NEGATIVE_INFINITY;
    let inView = !box.isEmpty();
    for (let i = 0; i < 8 && inView; i++) {
      corner
        .set(
          i & 1 ? box.max.x : box.min.x,
          i & 2 ? box.max.y : box.min.y,
          i & 4 ? box.max.z : box.min.z,
        )
        .project(this.camera);
      if (Math.abs(corner.z) > 1) inView = false; // behind the eye, or beyond the far plane
      const x = ((corner.x + 1) / 2) * this.width;
      const y = ((1 - corner.y) / 2) * this.height;
      left = Math.min(left, x);
      right = Math.max(right, x);
      top = Math.min(top, y);
      bottom = Math.max(bottom, y);
    }
    // Wholly off to one side counts as out of view too.
    if (right < 0 || left > this.width || bottom < 0 || top > this.height) inView = false;

    const { style } = element;
    if (inView) {
      style.transform = `translate(${left}px, ${top}px)`;
      style.width = `${right - left}px`;
      style.height = `${bottom - top}px`;
    } else {
      style.transform = `translate(${this.width / 2}px, ${this.height / 2}px)`;
      style.width = "1px";
      style.height = "1px";
    }
  }

  /** In development: a mark that can be clicked but has no name is announced only as "button". */
  private warnAboutUnnamed(twins: NodeTwin[]): void {
    if (!import.meta.env.DEV) return;
    for (const node of unnamed(twins)) {
      if (this.warned.has(node)) continue;
      this.warned.add(node);
      console.warn(
        `d3-scene: a <${node.tagName}> has a click listener but no name. Give it one, for ` +
          `keyboards and screen readers: .attr("aria-label", (d) => …)`,
        node,
      );
    }
  }
}
