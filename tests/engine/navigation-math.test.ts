import { describe, expect, test } from "vitest";
import {
  clampPitch,
  FOCUS_RANGE,
  focusOf,
  isValidPosition,
  moveWithCollision,
  shortestArc,
  touchAxis,
  zoneAt,
} from "../../src/engine/navigation-math";
import type { Anchor, NavSpec, Pose, Vec2 } from "../../src/scenegraph/Manifest";

// A 10 m square room, x and z from -5 to 5, with a 2 m square counter whose corners are (2, 2)
// and (4, 4). The player's radius is 0.3 m.
const room: NavSpec = {
  eyeHeight: 1.6,
  radius: 0.3,
  walkable: [
    [
      [-5, -5],
      [5, -5],
      [5, 5],
      [-5, 5],
    ],
  ],
  obstacles: [
    [
      [2, 2],
      [4, 2],
      [4, 4],
      [2, 4],
    ],
  ],
  spawn: { x: 0, z: 0, yaw: 0, pitch: 0 },
};

describe("isValidPosition", () => {
  test.each<[string, Vec2, boolean]>([
    ["the middle of the room", [0, 0], true],
    ["outside the room", [6, 0], false],
    ["inside the room but closer than the radius to a wall", [4.8, 0], false],
    ["exactly the radius from a wall", [4.7, 0], true],
    ["inside the counter", [3, 3], false],
    ["outside the counter but closer than the radius to it", [1.8, 3], false],
    ["closer than the radius to the counter's corner, diagonally", [1.85, 1.85], false],
    ["just clear of the counter's corner, diagonally", [1.75, 1.75], true],
  ])("%s", (_name, p, valid) => {
    expect(isValidPosition(p, room)).toBe(valid);
  });

  test("a second walkable polygon counts as floor too", () => {
    const twoRooms: NavSpec = {
      ...room,
      walkable: [
        ...room.walkable,
        [
          [10, -1],
          [12, -1],
          [12, 1],
          [10, 1],
        ],
      ],
    };
    expect(isValidPosition([11, 0], twoRooms)).toBe(true);
    expect(isValidPosition([11, 0], room)).toBe(false);
  });
});

describe("moveWithCollision", () => {
  test.each<[string, Vec2, Vec2, Vec2]>([
    ["a move in open floor goes through unchanged", [0, 0], [0.1, -0.1], [0.1, -0.1]],
    // Moving diagonally into the +z wall keeps the x part of the move and drops the z part.
    ["a diagonal move into a wall slides along it", [0, 4.65], [0.1, 4.75], [0.1, 4.65]],
    ["a move straight into a wall stays put", [0, 4.65], [0, 4.75], [0, 4.65]],
    // Sliding along either wall of the corner runs into the other one.
    ["a diagonal move into a corner stays put", [4.65, 4.65], [4.75, 4.75], [4.65, 4.65]],
    // The counter's -x face is at x = 2; its clearance line is at x = 1.7.
    ["a diagonal move into an obstacle slides along it", [1.65, 3], [1.75, 3.1], [1.65, 3.1]],
    ["the radius stops the player short of the wall", [4.65, 0], [4.75, 0], [4.65, 0]],
  ])("%s", (_name, from, to, expected) => {
    const result = moveWithCollision(from, to, room);
    expect(result[0]).toBeCloseTo(expected[0], 9);
    expect(result[1]).toBeCloseTo(expected[1], 9);
  });

  test("a player sliding along a wall for many frames does not stick to it", () => {
    let p: Vec2 = [0, 4.7]; // exactly the radius from the +z wall
    for (let i = 0; i < 100; i++) p = moveWithCollision(p, [p[0] + 0.02, p[1] + 0.02], room);
    expect(p[0]).toBeCloseTo(2, 9);
    expect(p[1]).toBeCloseTo(4.7, 9);
  });
});

/** An anchor at floor position [x, z] with the given extras. */
function anchorAt(id: string, x: number, z: number, extra: Partial<Anchor>, y = 0.9): Anchor {
  return { id, type: "station", position: [x, y, z], quaternion: [0, 0, 0, 1], ...extra };
}

describe("zoneAt", () => {
  const grill = anchorAt("grill", 0, 0, { trigger: { radius: 2 } });
  const salad = anchorAt("salad", 3, 0, { trigger: { radius: 2 } });
  const plain = anchorAt("plain", 0, 0, { surface: { width: 1, depth: 1 } });
  const anchors = [grill, salad, plain];

  test.each<[string, Vec2, string | null, string | null]>([
    ["outside every trigger", [-5, 0], null, null],
    ["inside one trigger", [-1, 0], null, "grill"],
    ["inside two triggers, the nearer centre wins", [1.9, 0], null, "salad"],
    ["just past the radius, still within 1.15 × radius, stays in", [0, 2.2], "grill", "grill"],
    ["just past the radius, not already in, does not enter", [0, 2.2], null, null],
    ["past 1.15 × radius, leaves", [0, 2.31], "grill", null],
    [
      "inside the overlap, the current zone is kept although another is nearer",
      [2, 0],
      "grill",
      "grill",
    ],
    ["the current zone's anchor is gone, so the nearest trigger wins", [-1, 0], "removed", "grill"],
  ])("%s", (_name, p, current, expected) => {
    expect(zoneAt(p, anchors, current)).toBe(expected);
  });
});

describe("focusOf", () => {
  // The eye is 1.6 m up; these anchors are at eye height, so pitch 0 looks straight at them.
  const ahead = anchorAt("ahead", 0, -3, { surface: { width: 1, depth: 1 } }, 1.6);
  const left15 = anchorAt(
    "left15",
    -3 * Math.tan((15 * Math.PI) / 180),
    -3,
    { trigger: { radius: 1 } },
    1.6,
  );
  const left25 = anchorAt(
    "left25",
    -3 * Math.tan((25 * Math.PI) / 180),
    -3,
    { trigger: { radius: 1 } },
    1.6,
  );
  const bare = anchorAt("bare", 0, -2, {}, 1.6); // no surface and no trigger: never focused
  const far = anchorAt("far", 0, -(FOCUS_RANGE + 0.5), { surface: { width: 1, depth: 1 } }, 1.6);
  const looking = (yaw: number, pitch = 0): Pose => ({ x: 0, z: 0, yaw, pitch });
  const degrees = (d: number) => (d * Math.PI) / 180;

  test.each<[string, Pose, Anchor[], string | null]>([
    ["straight ahead", looking(0), [ahead, left15], "ahead"],
    [
      "the best aligned wins when two are in the cone",
      looking(degrees(12)),
      [ahead, left15],
      "left15",
    ],
    ["15° off the view direction is inside the 20° cone", looking(0), [left15], "left15"],
    ["25° off the view direction is outside it", looking(0), [left25], null],
    ["an anchor without a surface or trigger is ignored", looking(0), [bare], null],
    ["beyond 4 m is ignored", looking(0), [far], null],
    ["behind the player is ignored", looking(Math.PI), [ahead], null],
    [
      "looking 30° up takes an eye-height anchor out of the cone",
      looking(0, degrees(30)),
      [ahead],
      null,
    ],
  ])("%s", (_name, pose, anchors, expected) => {
    expect(focusOf(pose, 1.6, anchors)).toBe(expected);
  });

  test("a tray well below eye level is in focus when the player looks down at it", () => {
    const well = anchorAt("well", 0, -1, { surface: { width: 0.5, depth: 0.3 } }, 0.9);
    const downAngle = Math.atan2(1.6 - 0.9, 1); // about 35°
    expect(focusOf(looking(0), 1.6, [well])).toBeNull();
    expect(focusOf(looking(0, -downAngle), 1.6, [well])).toBe("well");
  });
});

describe("shortestArc", () => {
  const degrees = (d: number) => (d * Math.PI) / 180;
  test.each<[string, number, number, number]>([
    ["a small left turn", 0, 30, 30],
    ["a small right turn", 30, 0, -30],
    ["across ±180° it goes the short way", 170, -170, 20],
    ["and back again", -170, 170, -20],
    ["a yaw that has wound past a full turn", 0, 370, 10],
    ["from a wound-up yaw", 720 + 10, 0, -10],
  ])("%s", (_name, from, to, expected) => {
    expect(shortestArc(degrees(from), degrees(to))).toBeCloseTo(degrees(expected), 9);
  });
});

test("pitch is clamped to ±60°", () => {
  expect(clampPitch(2)).toBeCloseTo(Math.PI / 3, 9);
  expect(clampPitch(-2)).toBeCloseTo(-Math.PI / 3, 9);
  expect(clampPitch(0.5)).toBe(0.5);
});

test.each<[number, number]>([
  [0, 0],
  [12, 0], // a tap that wobbles stays inside the dead zone
  [-12, 0],
  [52, 0.5],
  [-52, -0.5],
  [92, 1],
  [500, 1],
])("touchAxis(%s px) is %s of full speed", (offset, expected) => {
  expect(touchAxis(offset)).toBeCloseTo(expected, 9);
});
