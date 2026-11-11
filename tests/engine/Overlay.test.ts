import { PerspectiveCamera } from "three";
import { expect, test } from "vitest";
import { LABEL_MAX_DISTANCE, projectLabel } from "../../src/engine/Overlay";

// A camera at the origin looking down -Z with a 90° vertical field of view and a square aspect:
// a point at (1, 0, -1) is exactly on the right edge of the view, (0, 1, -1) on the top edge.
function cameraAtOrigin() {
  const camera = new PerspectiveCamera(90, 1, 0.1, 100);
  camera.updateMatrixWorld();
  return camera;
}

const W = 800;
const H = 800;

test("a point straight ahead lands in the middle of the container", () => {
  const pos = projectLabel(cameraAtOrigin(), [0, 0, -5], W, H);
  expect(pos?.x).toBeCloseTo(W / 2);
  expect(pos?.y).toBeCloseTo(H / 2);
});

test("points on the edges of the view land on the container's edges, with y pointing down", () => {
  const camera = cameraAtOrigin();
  expect(projectLabel(camera, [1, 0, -1], W, H)?.x).toBeCloseTo(W);
  expect(projectLabel(camera, [-1, 0, -1], W, H)?.x).toBeCloseTo(0);
  expect(projectLabel(camera, [0, 1, -1], W, H)?.y).toBeCloseTo(0);
  expect(projectLabel(camera, [0, -1, -1], W, H)?.y).toBeCloseTo(H);
});

test("a point behind the camera is hidden", () => {
  expect(projectLabel(cameraAtOrigin(), [0, 0, 5], W, H)).toBeNull();
  expect(projectLabel(cameraAtOrigin(), [3, 1, 0.5], W, H)).toBeNull();
});

test("a point beyond the maximum distance is hidden, one just inside is not", () => {
  const camera = cameraAtOrigin();
  expect(projectLabel(camera, [0, 0, -(LABEL_MAX_DISTANCE + 0.1)], W, H)).toBeNull();
  expect(projectLabel(camera, [0, 0, -(LABEL_MAX_DISTANCE - 0.1)], W, H)).not.toBeNull();
});

test("the projection follows the camera when it moves and turns", () => {
  const camera = cameraAtOrigin();
  camera.position.set(10, 1.6, 10);
  camera.rotation.set(0, Math.PI / 2, 0); // now looking down -X
  camera.updateMatrixWorld();

  const ahead = projectLabel(camera, [5, 1.6, 10], W, H);
  expect(ahead?.x).toBeCloseTo(W / 2);
  expect(ahead?.y).toBeCloseTo(H / 2);
  expect(projectLabel(camera, [5, 1.6, 5], W, H)?.x).toBeCloseTo(W); // -Z is now to the right
  expect(projectLabel(camera, [15, 1.6, 10], W, H)).toBeNull(); // +X is now behind
});
