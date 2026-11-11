// A development-only page that runs the renderer and the scene loader on their own, without
// mount(), so e2e/harness.spec.ts can test them on a real GPU: is the splat drawn, does a cutout
// remove splats, do meshes and splats hide each other correctly, does resize follow the container.
//
//   pnpm dev, then open /e2e/harness/?scene=test
//
// Everything the tests use is on window.__harness.

import "../../src/base.css";
import { SplatMesh } from "@sparkjsdev/spark";
import { BoxGeometry, Color, Mesh, MeshBasicMaterial, Raycaster, Vector3 } from "three";
import { createRenderer } from "../../src/renderer";
import { loadScene } from "../../src/scene-loader";
import type { Vec3 } from "../../src/types";

type Rgb = [number, number, number];

const stage = document.querySelector<HTMLElement>("#stage");
if (!stage) throw new Error("no #stage element");
const canvas = document.createElement("canvas");
canvas.className = "app-canvas";
stage.append(canvas);

const { renderer, scene, camera, resize } = createRenderer(canvas);
new ResizeObserver(() => resize(stage.clientWidth, stage.clientHeight)).observe(stage);

const harness = {
  /** Set when loading has finished, one way or the other. */
  ready: false,
  error: null as string | null,
  /** Every progress sentence loadScene reported, in order. */
  stages: [] as string[],
  camera,
  clearColor: rgbOf(renderer.getClearColor(new Color())),
  modelIds: [] as string[],
  setCutout: (_id: string, _enabled: boolean): void => {
    throw new Error("the scene has not loaded yet");
  },
  /** Distance straight down from `from` to the collision proxy, or null if nothing is below. */
  proxyDistanceBelow: (_from: Vec3): number | null => null,

  /** The colour drawn at a world point, averaged over a 5 × 5 pixel patch. */
  pixelAt(point: Vec3): Rgb {
    const ndc = new Vector3(...point).project(camera);
    const gl = renderer.getContext();
    const x = Math.round((ndc.x * 0.5 + 0.5) * gl.drawingBufferWidth);
    const y = Math.round((ndc.y * 0.5 + 0.5) * gl.drawingBufferHeight);
    const patch = new Uint8Array(5 * 5 * 4);
    // WebGL keeps the picture only until the browser has shown it, so draw and read in one go.
    renderer.render(scene, camera);
    gl.readPixels(x - 2, y - 2, 5, 5, gl.RGBA, gl.UNSIGNED_BYTE, patch);
    const sum = [0, 0, 0];
    patch.forEach((value, index) => {
      if (index % 4 < 3) sum[index % 4] = (sum[index % 4] ?? 0) + value;
    });
    return sum.map((channel) => Math.round(channel / 25)) as Rgb;
  },

  /** Adds an opaque, unlit box: what a scene-node primitive is (§2.3 rule 1). */
  addBox(center: Vec3, size: number, color: string) {
    const box = new Mesh(new BoxGeometry(size, size, size), new MeshBasicMaterial({ color }));
    box.position.set(...center);
    scene.add(box);
  },

  setSplatsVisible(visible: boolean) {
    for (const child of scene.children) if (child instanceof SplatMesh) child.visible = visible;
  },
};
Object.assign(window, { __harness: harness, __scene: scene });

function rgbOf(color: Color): Rgb {
  // getHex with no argument converts to sRGB, the colour space of the pixels on screen.
  const hex = color.getHex();
  return [(hex >> 16) & 255, (hex >> 8) & 255, hex & 255];
}

function frame() {
  renderer.render(scene, camera);
  requestAnimationFrame(frame);
}

const sceneId = new URLSearchParams(location.search).get("scene") ?? "test";
try {
  const loaded = await loadScene(`/scenes/${sceneId}/scene.json`, scene, (stage) =>
    harness.stages.push(stage),
  );
  const { nav } = loaded.manifest;
  camera.position.set(nav.spawn.x, nav.eyeHeight, nav.spawn.z);
  camera.rotation.set(nav.spawn.pitch, nav.spawn.yaw, 0, "YXZ");

  harness.modelIds = [...loaded.models.keys()];
  harness.setCutout = loaded.setCutout;
  harness.proxyDistanceBelow = (from) => {
    if (!loaded.proxy) return null;
    const ray = new Raycaster(new Vector3(...from), new Vector3(0, -1, 0));
    return ray.intersectObject(loaded.proxy)[0]?.distance ?? null;
  };
  requestAnimationFrame(frame);
} catch (error) {
  harness.error = error instanceof Error ? error.message : String(error);
}
harness.ready = true;
