// HTML laid over the canvas: four panels around the edges, labels that follow points in the room,
// and one free layer for anything placed by its own CSS.
//
//   container            the element the 3D view was given; must be a positioning context
//     canvas             (SceneView)
//     .ov-world          labels that follow a point in the room
//     .ov-ui             measures the container for the container queries in overlay.css
//       .ov-grid         CSS grid of the four panels
//         .ov-panel ×4   top, left, right, bottom
//     .ov-free           covers the whole view; what is appended to it is positioned by its own CSS
//     .ov-modal          loading, the "enter" button, errors (filled by SceneView)
//
// Screen readers: each panel is plain DOM, so a chart describes itself the ordinary way, e.g.
//   overlay.panel("right").append("svg").attr("role", "img").attr("aria-label", "…");
// or, for a longer description, a paragraph only screen readers see:
//   overlay.panel("right").append("p").attr("class", "ov-sr-only").text("…");

import "../styles/overlay.css";
import { type Selection, select } from "d3";
import { type Camera, Vector3 } from "three";
import type { Vec3 } from "../scenegraph/Manifest";

export type Slot = "top" | "left" | "right" | "bottom";
const SLOTS: Slot[] = ["top", "left", "right", "bottom"];

/** A d3 selection of one HTML element. */
export type HtmlSelection = Selection<HTMLElement, unknown, null, undefined>;

/** Labels farther than this from the camera are hidden, in metres. */
export const LABEL_MAX_DISTANCE = 12;

const scratch = new Vector3();

/**
 * Where a world point lands in a width × height container, in CSS pixels from its top-left corner,
 * or null when the point is behind the camera or farther than LABEL_MAX_DISTANCE. Points off to the
 * side still get a position; the world layer clips them.
 */
export function projectLabel(
  camera: Camera,
  point: Vec3,
  width: number,
  height: number,
): { x: number; y: number } | null {
  const p = scratch.set(point[0], point[1], point[2]).applyMatrix4(camera.matrixWorldInverse);
  // Camera space looks down -Z, so z >= 0 is beside or behind the eye.
  if (p.z >= 0 || p.length() > LABEL_MAX_DISTANCE) return null;
  p.applyMatrix4(camera.projectionMatrix); // to normalized device coordinates, -1..1
  return { x: ((p.x + 1) / 2) * width, y: ((1 - p.y) / 2) * height };
}

interface Label {
  element: HTMLElement;
  at: () => Vec3 | null;
  visible: boolean;
}

export class Overlay {
  /** Where SceneView puts the loading, "enter" and error panels: above everything else. */
  readonly modal: HTMLElement;

  private readonly world: HTMLElement;
  private readonly ui: HTMLElement;
  private readonly free: HTMLElement;
  private readonly panels: Map<Slot, HTMLElement>;
  private readonly labels = new Set<Label>();
  private readonly observer: ResizeObserver;
  // The frame loop must not read layout (a forced layout every frame is the classic cause of
  // jank), so the container's size is read once and then kept current by the observer.
  private width: number;
  private height: number;

  constructor(container: HTMLElement) {
    this.world = div("ov-world");
    this.ui = div("ov-ui");
    this.free = div("ov-free");
    this.modal = div("ov-modal");
    const grid = div("ov-grid");
    this.panels = new Map(SLOTS.map((slot) => [slot, div(`ov-panel ov-panel-${slot}`)]));
    grid.append(...this.panels.values());
    this.ui.append(grid);
    container.append(this.world, this.ui, this.free, this.modal);

    this.width = container.clientWidth;
    this.height = container.clientHeight;
    this.observer = new ResizeObserver(([entry]) => {
      if (!entry) return;
      this.width = entry.contentRect.width;
      this.height = entry.contentRect.height;
    });
    this.observer.observe(container);
  }

  /** One of the four panels, as a d3 selection: append a chart to it. */
  panel(slot: Slot): HtmlSelection {
    const panel = this.panels.get(slot);
    if (!panel) throw new Error(`overlay.panel: unknown slot "${slot}"`);
    return select(panel);
  }

  /**
   * The free layer, as a d3 selection: it covers the whole view, above the panels. Append to it
   * and place what you append with CSS (centred, full-width, a corner, anywhere). The layer lets
   * clicks and drags through to the scene; give a child `pointer-events: auto` to make it
   * clickable.
   */
  layer(): HtmlSelection {
    return select(this.free);
  }

  /**
   * A new <div> that follows a point in the room, as a d3 selection: give it text or children.
   * `at` is asked for the point every frame; returning null hides the label. The label goes away
   * when its <div> is removed, by `selection.remove()` or otherwise.
   */
  label(at: () => Vec3 | null): HtmlSelection {
    const label: Label = { element: div("ov-label"), at, visible: true };
    setVisible(label, false); // until the first update() places it
    this.world.append(label.element);
    this.labels.add(label);
    return select(label.element);
  }

  /** Moves every label to where its point now appears. Called once per frame. */
  update(camera: Camera): void {
    for (const label of this.labels) {
      if (label.element.parentNode !== this.world) {
        this.labels.delete(label); // its <div> was removed
        continue;
      }
      const point = label.at();
      const position = point && projectLabel(camera, point, this.width, this.height);
      setVisible(label, position !== null);
      // Only transform is written: it moves the label on the compositor without a layout pass.
      // The second translate puts the label's bottom centre on the point.
      if (position) {
        label.element.style.transform = `translate(${position.x}px, ${position.y}px) translate(-50%, -100%)`;
      }
    }
  }

  dispose(): void {
    this.observer.disconnect();
    this.labels.clear();
    this.world.remove();
    this.ui.remove();
    this.free.remove();
    this.modal.remove();
  }
}

function div(className: string): HTMLDivElement {
  const element = document.createElement("div");
  element.className = className;
  return element;
}

// visibility, not display: hiding this way does not change layout. Written only on change.
function setVisible(label: Label, visible: boolean): void {
  if (label.visible === visible) return;
  label.visible = visible;
  label.element.style.visibility = visible ? "" : "hidden";
}
