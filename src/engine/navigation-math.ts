// Pure functions for navigation: collision against the walkable polygons, zone, focus, shortest
// yaw arc (docs/architecture.md §6). Lane C. No DOM and no three.js here, so it unit-tests in Node.
//
// Everything happens on the floor plane: a point is [x, z] in world metres (§5.1). Polygons are
// lists of [x, z] corners; the last corner joins back to the first, and either winding works.

import type { Anchor, NavSpec, Pose, Vec2 } from "../scenegraph/Manifest";

// ---- Angles

/** The same angle, brought into [-π, π). */
export function wrapAngle(radians: number): number {
  const turn = 2 * Math.PI;
  return ((((radians + Math.PI) % turn) + turn) % turn) - Math.PI;
}

/**
 * How far to turn from yaw `from` to face yaw `to`, the short way round: a value in [-π, π).
 * Positive turns left (§5.1). A guided move from 170° to -170° should turn 20°, not 340°.
 */
export function shortestArc(from: number, to: number): number {
  return wrapAngle(to - from);
}

export const MAX_PITCH = Math.PI / 3; // ±60° (§5.1)

export function clampPitch(pitch: number): number {
  return Math.max(-MAX_PITCH, Math.min(MAX_PITCH, pitch));
}

// ---- Collision

/** Each side of a polygon as [start, end]. */
function sides(polygon: readonly Vec2[]): [Vec2, Vec2][] {
  return polygon.map((a, i) => [a, polygon[(i + 1) % polygon.length] ?? a]);
}

/** Every side of every walkable and obstacle polygon. */
function allSides(nav: NavSpec): [Vec2, Vec2][] {
  return [...nav.walkable, ...nav.obstacles].flatMap(sides);
}

/** Even-odd rule: a ray from p towards +x crosses the boundary an odd number of times. */
export function insidePolygon(p: Vec2, polygon: readonly Vec2[]): boolean {
  const [x, z] = p;
  let inside = false;
  for (const [[ax, az], [bx, bz]] of sides(polygon)) {
    const straddles = az > z !== bz > z;
    if (straddles && x < ax + ((z - az) * (bx - ax)) / (bz - az)) inside = !inside;
  }
  return inside;
}

/** Distance from p to the segment a–b. */
export function distanceToSegment(p: Vec2, a: Vec2, b: Vec2): number {
  const [dx, dz] = [b[0] - a[0], b[1] - a[1]];
  const lengthSq = dx * dx + dz * dz;
  // t is where p projects onto the line through a and b: 0 at a, 1 at b. Clamp it to the segment.
  const t =
    lengthSq === 0
      ? 0
      : Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / lengthSq));
  return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dz));
}

// A slide along a wall keeps the distance to that wall the same, but floating-point rounding can
// put it a hair under the radius. Without this tolerance the player would stick to every wall
// they had touched.
const EPSILON = 1e-9;

/**
 * Where the player may stand: inside some walkable polygon, outside every obstacle, and at least
 * `nav.radius` from every side of both.
 */
export function isValidPosition(p: Vec2, nav: NavSpec): boolean {
  if (!nav.walkable.some((polygon) => insidePolygon(p, polygon))) return false;
  if (nav.obstacles.some((polygon) => insidePolygon(p, polygon))) return false;
  return allSides(nav).every(([a, b]) => distanceToSegment(p, a, b) >= nav.radius - EPSILON);
}

/**
 * Move from `from` towards `to`. If `to` is not a valid position, slide: keep only the part of
 * the move that runs along the side nearest `to`. If the slide is also invalid (a corner, where
 * sliding along one wall runs into the other), stay at `from`.
 *
 * The slide is tried once, not repeated against the next wall: one frame's move is a few
 * centimetres, so the next frame tries again from the new position, and a single try keeps the
 * rule something one can check by hand.
 */
export function moveWithCollision(from: Vec2, to: Vec2, nav: NavSpec): Vec2 {
  if (isValidPosition(to, nav)) return to;

  let nearest: [Vec2, Vec2] | null = null;
  let nearestDistance = Number.POSITIVE_INFINITY;
  for (const [a, b] of allSides(nav)) {
    const distance = distanceToSegment(to, a, b);
    if (distance < nearestDistance) [nearest, nearestDistance] = [[a, b], distance];
  }
  if (!nearest) return from;

  const [a, b] = nearest;
  const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
  if (length === 0) return from;
  const [ux, uz] = [(b[0] - a[0]) / length, (b[1] - a[1]) / length]; // unit vector along the side
  const slide = (to[0] - from[0]) * ux + (to[1] - from[1]) * uz; // signed length of the move along it
  const slid: Vec2 = [from[0] + slide * ux, from[1] + slide * uz];
  return isValidPosition(slid, nav) ? slid : from;
}

// ---- Zone and focus

/** An anchor's position on the floor. */
function floorPoint(anchor: Anchor): Vec2 {
  return [anchor.position[0], anchor.position[2]];
}

function floorDistance(p: Vec2, q: Vec2): number {
  return Math.hypot(p[0] - q[0], p[1] - q[1]);
}

// Entering a zone needs distance ≤ radius, but leaving it needs distance > radius × 1.15. Without
// that 15% band, a player standing on the edge would flicker in and out of the zone every frame
// and every panel bound to it would redraw each time.
export const ZONE_EXIT_FACTOR = 1.15;

/**
 * The anchor id whose trigger contains `p`, or null. `current` is the zone the player is in now:
 * they stay in it until they are more than radius × 1.15 from its centre, even if another trigger
 * is nearer. Otherwise, of the triggers that contain `p`, the nearest centre wins.
 */
export function zoneAt(p: Vec2, anchors: readonly Anchor[], current: string | null): string | null {
  const stay = anchors.find((anchor) => anchor.id === current);
  if (stay?.trigger) {
    if (floorDistance(p, floorPoint(stay)) <= stay.trigger.radius * ZONE_EXIT_FACTOR)
      return stay.id;
  }

  let best: string | null = null;
  let bestDistance = Number.POSITIVE_INFINITY;
  for (const anchor of anchors) {
    if (!anchor.trigger) continue;
    const distance = floorDistance(p, floorPoint(anchor));
    if (distance <= anchor.trigger.radius && distance < bestDistance) {
      [best, bestDistance] = [anchor.id, distance];
    }
  }
  return best;
}

export const FOCUS_RANGE = 4; // metres, eye to anchor
export const FOCUS_HALF_ANGLE = (20 * Math.PI) / 180;

/**
 * The unit vector the camera looks along, in world [x, y, z]. Yaw 0 looks along -Z and positive
 * yaw turns left, towards -X; positive pitch looks up (§5.1).
 */
export function viewDirection(yaw: number, pitch: number): [number, number, number] {
  return [-Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), -Math.cos(yaw) * Math.cos(pitch)];
}

/**
 * The anchor the player is looking at, or null. Candidates are anchors with a `surface` or a
 * `trigger` within 4 m of the eye and within 20° of the view direction; the one closest to the
 * centre of view wins. This is measured in 3D from the eye, so looking down at a tray well counts
 * and looking over it does not.
 */
export function focusOf(pose: Pose, eyeHeight: number, anchors: readonly Anchor[]): string | null {
  const [vx, vy, vz] = viewDirection(pose.yaw, pose.pitch);
  let best: string | null = null;
  let bestCos = Math.cos(FOCUS_HALF_ANGLE);
  for (const anchor of anchors) {
    if (!anchor.surface && !anchor.trigger) continue;
    const [dx, dy, dz] = [
      anchor.position[0] - pose.x,
      anchor.position[1] - eyeHeight,
      anchor.position[2] - pose.z,
    ];
    const distance = Math.hypot(dx, dy, dz);
    if (distance === 0 || distance > FOCUS_RANGE) continue;
    // The cosine of the angle between the view direction and the direction to the anchor.
    const cos = (dx * vx + dy * vy + dz * vz) / distance;
    if (cos >= bestCos) [best, bestCos] = [anchor.id, cos];
  }
  return best;
}

// ---- Touch

export const TOUCH_DEAD_ZONE_PX = 12;
/** Past the dead zone, a finger this many further pixels away gives full speed. */
export const TOUCH_FULL_SPEED_PX = 80;

/**
 * A touch drag works like a joystick centred on the touch-down point. Maps one axis of the
 * finger's offset (CSS px) to a speed fraction in [-1, 1]: 0 inside the dead zone, so a tap never
 * moves, then rising linearly to full speed.
 */
export function touchAxis(offsetPx: number): number {
  const beyond = Math.abs(offsetPx) - TOUCH_DEAD_ZONE_PX;
  if (beyond <= 0) return 0;
  return Math.sign(offsetPx) * Math.min(1, beyond / TOUCH_FULL_SPEED_PX);
}
