// The ?debug view and the anchor pick tool (docs/architecture.md §12.1, Lane E).

import type { Object3D, Scene } from "three";
import type { Nav, Overlay, SceneManifest, SceneNode } from "./types";

export function installDebug(_app: {
  scene: Scene;
  root: SceneNode;
  manifest: SceneManifest;
  proxy: Object3D | null;
  nav: Nav;
  overlay: Overlay;
}): void {
  throw new Error("not implemented: installDebug (Lane E)");
}
