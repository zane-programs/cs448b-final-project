// Input, movement, zone and focus, guided moves (docs/architecture.md §6). Lane C.

import type { PerspectiveCamera } from "three";
import type { Nav, SceneManifest, State } from "./types";

export function createNav(
  _canvas: HTMLCanvasElement,
  _camera: PerspectiveCamera,
  _manifest: SceneManifest,
  _state: State,
): Nav & { update(dtSeconds: number): void; dispose(): void } {
  throw new Error("not implemented: createNav (Lane C)");
}
