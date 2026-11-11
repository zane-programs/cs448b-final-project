// A development-only page that runs the renderer and the scene loader on their own, without a
// SceneView, so e2e/harness.spec.ts can test them on a real GPU: is the splat drawn, does a cutout
// remove splats, do meshes and splats hide each other correctly, does resize follow the container.
//
//   just dev (or pnpm dev), then open http://localhost:5173/e2e/harness/?scene=test
//
// Everything the tests use is on window.__harness.

import "../../src/styles/base.css";
import { SplatMesh } from "@sparkjsdev/spark";
import { BoxGeometry, Mesh, MeshBasicMaterial, Raycaster, Vector3 } from "three";
import { Renderer } from "../../src/engine/Renderer";
import type { Vec3 } from "../../src/scenegraph/Manifest";
import { SceneAssets } from "../../src/scenegraph/SceneAssets";

const stage = document.querySelector<HTMLElement>("#stage");
if (!stage) throw new Error("no #stage element");
const canvas = document.createElement("canvas");
canvas.className = "scene-canvas";
stage.append(canvas);

const renderer = new Renderer(canvas);
const { scene, camera } = renderer;
new ResizeObserver(() => renderer.resize(stage.clientWidth, stage.clientHeight)).observe(stage);

const harness = {
  /** Set when loading has finished, one way or the other. */
  ready: false,
  error: null as string | null,
  /** Every progress sentence SceneAssets.load reported, in order. */
  stages: [] as string[],
  camera,
  modelIds: [] as string[],
  setCutout: (_id: string, _enabled: boolean): void => {
    throw new Error("the scene has not loaded yet");
  },
  /** Distance straight down from `from` to the collision proxy, or null if nothing is below. */
  proxyDistanceBelow: (_from: Vec3): number | null => null,

  pixelAt: (point: Vec3) => renderer.pixelAt(point),

  /**
   * Adds an unlit box set up as SceneNode.ts sets up a primitive: opaque by default (§2.3 rule 1);
   * with opacity below 1, blended, not writing depth, and drawn after the splats (rule 2).
   */
  addBox(center: Vec3, size: number, color: string, opacity = 1) {
    const blended = opacity < 1;
    const material = new MeshBasicMaterial({ color, opacity, transparent: blended });
    material.depthWrite = !blended;
    const box = new Mesh(new BoxGeometry(size, size, size), material);
    box.renderOrder = blended ? 1 : 0;
    box.position.set(...center);
    scene.add(box);
  },

  setSplatsVisible(visible: boolean) {
    for (const child of scene.children) if (child instanceof SplatMesh) child.visible = visible;
  },
};
Object.assign(window, { __harness: harness });
export type Harness = typeof harness;

// Spark only works out which splats to draw while it is being rendered, so keep rendering.
function frame() {
  renderer.render();
  requestAnimationFrame(frame);
}

const sceneId = new URLSearchParams(location.search).get("scene") ?? "test";
try {
  const assets = await SceneAssets.load(`/scenes/${sceneId}/scene.json`, renderer, (stage) =>
    harness.stages.push(stage),
  );
  const { nav } = assets.manifest;
  camera.position.set(nav.spawn.x, nav.eyeHeight, nav.spawn.z);
  camera.rotation.set(nav.spawn.pitch, nav.spawn.yaw, 0, "YXZ");

  harness.modelIds = [...assets.models.keys()];
  harness.setCutout = (id, enabled) => assets.setCutout(id, enabled);
  harness.proxyDistanceBelow = (from) => {
    if (!assets.proxy) return null;
    const ray = new Raycaster(new Vector3(...from), new Vector3(0, -1, 0));
    return ray.intersectObject(assets.proxy)[0]?.distance ?? null;
  };
  requestAnimationFrame(frame);
} catch (error) {
  harness.error = error instanceof Error ? error.message : String(error);
}
harness.ready = true;
