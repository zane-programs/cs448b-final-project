// scene.json → splats, cutouts, models, collision proxy (docs/architecture.md §5.2). Lane A.
// Anchors are not created here: app.ts turns them into scene nodes with a D3 join.

import type { Object3D, Scene } from "three";
import type { SceneManifest } from "./types";

export function loadScene(
  _manifestUrl: string,
  _scene: Scene,
  _onProgress: (stage: string) => void,
): Promise<{
  manifest: SceneManifest;
  models: Map<string, Object3D>;
  proxy: Object3D | null;
  setCutout(id: string, enabled: boolean): void;
}> {
  throw new Error("not implemented: loadScene (Lane A)");
}
