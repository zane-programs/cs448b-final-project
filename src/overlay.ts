// DOM layers over the canvas: screen panels and world-anchored labels (docs/architecture.md §7).
//
//   container            whatever element mount() was given; must be a positioning context
//     canvas             (app.ts)
//     .ov-world          world-anchored labels
//     .ov-ui             measures the container for the container queries in overlay.css
//       .ov-grid         CSS grid of the four panels
//         .ov-panel ×4   top, left, right, bottom
//     .ov-modal          loading, the "enter" button, errors (filled by app.ts)
//
// Screen readers: each panel is plain DOM, so a chart describes itself the ordinary way, e.g.
//   d3.select(overlay.panel("right")).append("svg").attr("role", "img").attr("aria-label", "…");
// or, for a longer description, a paragraph only screen readers see:
//   d3.select(overlay.panel("right")).append("p").attr("class", "ov-sr-only").text("…");

import "./styles/overlay.css";
import { type Camera, Vector3 } from "three";
import type { Overlay, Slot, Vec3 } from "./types";

/** Labels farther than this from the camera are hidden (§7), in metres. */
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
  el: HTMLElement;
  at: () => Vec3 | null;
  visible: boolean;
}

export function createOverlay(
  container: HTMLElement,
): Overlay & { update(camera: Camera): void; dispose(): void } {
  const world = div("ov-world");
  const ui = div("ov-ui");
  const grid = div("ov-grid");
  const modal = div("ov-modal");
  ui.append(grid);
  container.append(world, ui, modal);

  const slots: Slot[] = ["top", "left", "right", "bottom"];
  const panels = new Map(slots.map((slot) => [slot, div(`ov-panel ov-panel-${slot}`)]));
  grid.append(...panels.values());

  // The frame loop must not read layout (a forced layout every frame is the classic cause of
  // jank), so the container size is read once here and then kept current by the observer.
  let width = container.clientWidth;
  let height = container.clientHeight;
  const observer = new ResizeObserver(([entry]) => {
    if (!entry) return;
    width = entry.contentRect.width;
    height = entry.contentRect.height;
  });
  observer.observe(container);

  const labels = new Set<Label>();

  return {
    panel(slot) {
      const panel = panels.get(slot);
      if (!panel) throw new Error(`overlay.panel: unknown slot "${slot}"`);
      return panel;
    },

    label(el, at) {
      const label: Label = { el, at, visible: true };
      setVisible(label, false); // until the first update() places it
      world.append(el);
      labels.add(label);
      return () => {
        labels.delete(label);
        el.remove();
      };
    },

    update(camera) {
      for (const label of labels) {
        const point = label.at();
        const pos = point && projectLabel(camera, point, width, height);
        setVisible(label, pos !== null);
        // Only transform is written: it moves the label on the compositor without a layout pass.
        // The second translate puts the label's bottom centre on the point.
        if (pos) {
          label.el.style.transform = `translate(${pos.x}px, ${pos.y}px) translate(-50%, -100%)`;
        }
      }
    },

    dispose() {
      observer.disconnect();
      labels.clear();
      world.remove();
      ui.remove();
      modal.remove();
    },
  };
}

function div(className: string): HTMLDivElement {
  const el = document.createElement("div");
  el.className = className;
  return el;
}

// visibility, not display: hiding this way does not change layout. Written only on change.
function setVisible(label: Label, visible: boolean) {
  if (label.visible === visible) return;
  label.visible = visible;
  label.el.style.visibility = visible ? "" : "hidden";
}
