// The geometry of the debug view (src/engine/debug-math.ts): the outlines it draws and what the pick tool
// copies. What it draws on a real GPU, and a real click, are tested in e2e/smoke.spec.ts.

import { Quaternion, Vector3 } from "three";
import { describe, expect, test } from "vitest";
import { edgesOf, formatPick, pickResult } from "../../../lib/debug/debug-math";
import type { Vec2, Vec3 } from "../../../lib/render/Manifest";

describe("edgesOf", () => {
  // Not a rectangle, so that every side has its own length and heading.
  const polygon: Vec2[] = [
    [0, 0],
    [2, 0],
    [3, -1],
    [0, -2],
  ];

  test("a box laid along each edge runs from one corner to the next", () => {
    const edges = edgesOf(polygon);
    expect(edges).toHaveLength(4);
    edges.forEach((edge, i) => {
      // Where the ends of a box of this length land once it is turned by ry about +Y.
      const half = new Vector3(edge.length / 2, 0, 0).applyAxisAngle(new Vector3(0, 1, 0), edge.ry);
      const centre = new Vector3(...edge.position);
      const start = centre.clone().sub(half);
      const end = centre.clone().add(half);
      const from = polygon[i] ?? [0, 0];
      const to = polygon[(i + 1) % polygon.length] ?? [0, 0];
      expect([start.x, start.y, start.z]).toEqual([
        expect.closeTo(from[0]),
        0,
        expect.closeTo(from[1]),
      ]);
      expect([end.x, end.z]).toEqual([expect.closeTo(to[0]), expect.closeTo(to[1])]);
    });
  });
});

describe("pickResult", () => {
  test("rounds the position to the millimetre and directions to 4 decimals", () => {
    const result = pickResult([1.23456, 0.90004, -0.0004], [0, 2, 0], [1.2, 1.6, 2]);
    expect(result.position).toEqual([1.235, 0.9, 0]);
    expect(result.normal).toEqual([0, 1, 0]); // normalized
    // -0.0004 rounds to -0, which must come out as a plain 0.
    expect(Object.is(result.position[2], -0)).toBe(false);
  });

  test("an anchor on a floor or counter, seen from straight in front, is not turned at all", () => {
    // The camera stands at +Z of the point, as the diner does in §5.1.
    const result = pickResult([0, 0.9, -3], [0, 1, 0], [0, 1.6, 0.5]);
    expect(result.quaternion).toEqual([0, 0, 0, 1]);
  });

  test("the quaternion's +Y is the normal and its +Z points toward the camera, along the surface", () => {
    const point: Vec3 = [-0.6, 1, -2.9];
    const normal = new Vector3(1, 0, 1).normalize(); // a wall at 45°
    const eye: Vec3 = [2, 1.6, 0.5];
    const result = pickResult(point, normal.toArray(), eye);

    const q = new Quaternion(...result.quaternion);
    const y = new Vector3(0, 1, 0).applyQuaternion(q);
    const z = new Vector3(0, 0, 1).applyQuaternion(q);
    expect(y.distanceTo(normal)).toBeLessThan(1e-3);
    expect(Math.abs(z.dot(normal))).toBeLessThan(1e-3); // lies along the surface
    // ...and is the direction to the camera with its component along the normal taken away.
    const toEye = new Vector3(...eye)
      .sub(new Vector3(...point))
      .projectOnPlane(normal)
      .normalize();
    expect(z.distanceTo(toEye)).toBeLessThan(1e-3);
  });

  test("looking straight down the normal still gives a valid frame", () => {
    for (const normal of [
      [0, 1, 0],
      [0, 0, 1],
    ] as Vec3[]) {
      const point: Vec3 = [0, 0, 0];
      const eye = new Vector3(...normal).multiplyScalar(2).toArray(); // on the normal itself
      const q = new Quaternion(...pickResult(point, normal, eye).quaternion);
      expect(q.length()).toBeCloseTo(1, 3);
      expect(new Vector3(0, 1, 0).applyQuaternion(q).toArray()).toEqual(
        normal.map((n) => expect.closeTo(n, 3)),
      );
    }
  });
});

test("formatPick writes JSON that reads back as the pick", () => {
  const pick = pickResult([0.6, 0.9, -2.8], [0, 1, 0], [0, 1.6, 0.5]);
  const text = formatPick(pick);
  expect(JSON.parse(text)).toEqual(pick);
  expect(text).toMatch(
    /^\{ "position": \[0\.6, 0\.9, -2\.8\], "normal": \[0, 1, 0\], "quaternion": /,
  );
});
