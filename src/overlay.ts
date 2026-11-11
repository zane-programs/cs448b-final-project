// DOM layers over the canvas: screen panels and world-anchored labels (docs/architecture.md §7).
// Lane D.

import type { Camera } from "three";
import type { Overlay } from "./types";

export function createOverlay(
  _container: HTMLElement,
): Overlay & { update(camera: Camera): void; dispose(): void } {
  throw new Error("not implemented: createOverlay (Lane D)");
}
