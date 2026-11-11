// Pure geometry for the ?debug view (DebugView.ts): the outlines it draws, and what the pick tool
// copies. No DOM and no scene, so debug-math.test.ts runs it in Node.

import { Matrix4, Quaternion, Vector3 } from "three";
import type { Quat, Vec2, Vec3 } from "../scenegraph/Manifest";

/** One side of a polygon, as the centre, length and heading of a <box> laid along it. */
export interface Edge {
  position: Vec3;
  length: number;
  /** Turn about +Y, radians, that points the box's length (its local +X) along the side. */
  ry: number;
}

/** The sides of a closed polygon of [x, z] points, at y = 0. */
export function edgesOf(polygon: readonly Vec2[]): Edge[] {
  return polygon.map(([x1, z1], i) => {
    const [x2, z2] = polygon[(i + 1) % polygon.length] ?? [x1, z1];
    // Turning by ry about +Y takes +X to (cos ry, 0, -sin ry), hence the minus sign.
    return {
      position: [(x1 + x2) / 2, 0, (z1 + z2) / 2],
      length: Math.hypot(x2 - x1, z2 - z1),
      ry: Math.atan2(-(z2 - z1), x2 - x1),
    };
  });
}

/** An anchor's surface, `width` along local X by `depth` along local Z, as a polygon in local XZ. */
export function rectangle({ width, depth }: { width: number; depth: number }): Vec2[] {
  const [w, d] = [width / 2, depth / 2];
  return [
    [-w, -d],
    [w, -d],
    [w, d],
    [-w, d],
  ];
}

/** What the pick tool copies: a point on a surface, in scene.json's frame and units. */
export interface Pick {
  /** World metres, to the millimetre. */
  position: Vec3;
  /** The surface normal, a unit vector. */
  normal: Vec3;
  /**
   * The orientation an anchor placed here would have (§5.1): local +Y along the normal, local +Z
   * toward where the camera stood, laid flat on the surface.
   */
  quaternion: Quat;
}

/** A hit at `point` on a surface with this `normal`, seen from `eye`, as the pick tool copies it. */
export function pickResult(point: Vec3, normal: Vec3, eye: Vec3): Pick {
  const y = new Vector3(...normal).normalize();
  // A direction laid flat on the surface, or null if it is (almost) along the normal.
  const flat = (direction: Vector3) => {
    const onSurface = direction.normalize().projectOnPlane(y);
    return onSurface.lengthSq() > 1e-4 ? onSurface.normalize() : null;
  };
  // Looking straight along the normal leaves no "toward the camera" on the surface; then world +Z,
  // or world +X if the surface faces along Z, stands in for it.
  const z =
    flat(new Vector3(...eye).sub(new Vector3(...point))) ??
    flat(new Vector3(0, 0, 1)) ??
    new Vector3(1, 0, 0).projectOnPlane(y).normalize();
  const x = new Vector3().crossVectors(y, z); // the diner's right
  const q = new Quaternion().setFromRotationMatrix(new Matrix4().makeBasis(x, y, z));
  const mm = roundTo(3);
  const unit = roundTo(4); // about 0.01° for a direction
  return {
    position: [mm(point[0]), mm(point[1]), mm(point[2])],
    normal: [unit(y.x), unit(y.y), unit(y.z)],
    quaternion: [unit(q.x), unit(q.y), unit(q.z), unit(q.w)],
  };
}

function roundTo(decimals: number): (n: number) => number {
  const scale = 10 ** decimals;
  return (n) => Math.round(n * scale) / scale + 0; // + 0 turns -0 into 0
}

/** The pick as one line of JSON, spaced the way scene.json is. */
export function formatPick({ position, normal, quaternion }: Pick): string {
  const list = (numbers: readonly number[]) => `[${numbers.join(", ")}]`;
  return `{ "position": ${list(position)}, "normal": ${list(normal)}, "quaternion": ${list(quaternion)} }`;
}
