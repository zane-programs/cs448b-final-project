// WebGLRenderer, Spark, camera and resize (docs/architecture.md §2.4).
//
// How splats and ordinary three.js objects end up in one picture (§2.2, §2.3): Spark draws every
// splat in the scene as ONE transparent mesh, the SparkRenderer added below, which tests depth but
// does not write it. three.js draws opaque objects first, so:
//   - an opaque mesh in front of a scanned surface hides it, and one behind it is hidden by it;
//   - a blended (transparent) mesh is drawn after the splats and shows through scanned surfaces;
//   - a depth-only mesh would punch a hole in the scan, so nothing here ever draws one.

import { SparkRenderer } from "@sparkjsdev/spark";
import {
  DirectionalLight,
  HemisphereLight,
  NoToneMapping,
  PerspectiveCamera,
  Scene,
  Vector3,
  WebGLRenderer,
} from "three";
import type { Vec3 } from "./types";

const MAX_PIXEL_RATIO = 1.5;
const CLEAR_COLOR = 0x111111;
const FOV_LANDSCAPE = 60; // vertical, degrees
const FOV_PORTRAIT = 75;

// How many splats of a paged .rad file may sit on the GPU at once, at 32 bytes each: about 270 MB
// on a desktop and 100 MB on a phone. Spark needs a multiple of its page size, 65,536.
const MAX_PAGED_SPLATS_DESKTOP = 128 * 65536;
const MAX_PAGED_SPLATS_PHONE = 48 * 65536;

/** "Phone" changes two numbers only: the paged-splat pool here and the SH cap in scene-loader.ts. */
export function isPhone(): boolean {
  return matchMedia("(pointer: coarse)").matches;
}

export function createRenderer(canvas: HTMLCanvasElement): {
  renderer: WebGLRenderer;
  scene: Scene;
  camera: PerspectiveCamera;
  resize(width: number, height: number): void;
} {
  // No MSAA: it does nothing for splats, which are blended quads, and costs a great deal.
  const renderer = new WebGLRenderer({
    canvas,
    antialias: false,
    powerPreference: "high-performance",
  });
  // With no tone mapping and MeshBasicMaterial, a D3 colour string reaches the screen unchanged.
  renderer.toneMapping = NoToneMapping;
  renderer.setClearColor(CLEAR_COLOR);

  const scene = new Scene();
  const spark = new SparkRenderer({
    renderer,
    // Keep full float32 splat positions on the GPU. The default packing has 16-bit positions,
    // which step by about 1.6 cm at the far corners of a hall 30 m from the origin.
    pagedExtSplats: true,
    maxPagedSplats: isPhone() ? MAX_PAGED_SPLATS_PHONE : MAX_PAGED_SPLATS_DESKTOP,
  });
  scene.add(spark);

  // Only glTF models with ordinary (lit) materials see these. Scene-node primitives and splats
  // are unlit, so their colours do not depend on them.
  const sun = new DirectionalLight(0xffffff, 1.5);
  sun.position.set(2, 5, 3);
  scene.add(new HemisphereLight(0xffffff, 0x555555, 2), sun);

  const camera = new PerspectiveCamera(FOV_LANDSCAPE, 1, 0.05, 200);

  function resize(width: number, height: number) {
    renderer.setPixelRatio(Math.min(devicePixelRatio, MAX_PIXEL_RATIO));
    renderer.setSize(width, height, false); // false: CSS sizes the canvas (base.css), not three.js
    camera.aspect = width / Math.max(height, 1);
    camera.fov = width < height ? FOV_PORTRAIT : FOV_LANDSCAPE;
    camera.updateProjectionMatrix();
  }

  return { renderer, scene, camera, resize };
}

/**
 * The colour drawn at a world point, as [r, g, b] 0–255, averaged over a 5 × 5 pixel patch.
 * For tests only (window.__app and the renderer harness): no assertion ever needs a screenshot.
 */
export function pixelAt(
  renderer: WebGLRenderer,
  scene: Scene,
  camera: PerspectiveCamera,
  point: Vec3,
): [number, number, number] {
  const ndc = new Vector3(...point).project(camera);
  const gl = renderer.getContext();
  const x = Math.round((ndc.x * 0.5 + 0.5) * gl.drawingBufferWidth);
  const y = Math.round((ndc.y * 0.5 + 0.5) * gl.drawingBufferHeight);
  const patch = new Uint8Array(5 * 5 * 4);
  // The browser clears the canvas once it has shown a frame, so reading it later gives nothing.
  // Drawing and reading in the same call is the only reliable way to see what is on screen.
  renderer.render(scene, camera);
  gl.readPixels(x - 2, y - 2, 5, 5, gl.RGBA, gl.UNSIGNED_BYTE, patch);
  const sum = [0, 0, 0];
  patch.forEach((value, index) => {
    const channel = index % 4;
    if (channel < 3) sum[channel] = (sum[channel] ?? 0) + value;
  });
  const [r = 0, g = 0, b = 0] = sum.map((total) => Math.round(total / 25));
  return [r, g, b];
}
