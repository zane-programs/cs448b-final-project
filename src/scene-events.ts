// Picking, and pointer events on scene nodes (docs/architecture.md §3.5). Lane B.

import type { Camera, Object3D } from "three";
import type { SceneNode } from "./types";

export function createScenePointer(
  _canvas: HTMLCanvasElement,
  _camera: Camera,
  _root: SceneNode,
  _proxy: Object3D | null,
): { update(): void; dispose(): void } {
  throw new Error("not implemented: createScenePointer (Lane B)");
}
