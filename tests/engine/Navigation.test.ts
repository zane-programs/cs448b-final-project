import { PerspectiveCamera } from "three";
import { beforeEach, describe, expect, test } from "vitest";
import { Navigation } from "../../src/engine/Navigation";
import type { SceneManifest } from "../../src/scenegraph/Manifest";
import { useD3Clock } from "../helpers/d3-clock";

const clock = useD3Clock();

/**
 * The few members of a canvas that Navigation.ts uses, on Node's own EventTarget. focus() and blur()
 * move the document's activeElement and fire the events a browser would.
 */
class StandInCanvas extends EventTarget {
  style = { touchAction: "" };
  ownerDocument = { activeElement: null as unknown };
  focus() {
    if (this.ownerDocument.activeElement === this) return;
    this.ownerDocument.activeElement = this;
    this.dispatchEvent(new Event("focus"));
  }
  blur() {
    if (this.ownerDocument.activeElement !== this) return;
    this.ownerDocument.activeElement = null;
    this.dispatchEvent(new Event("blur"));
  }
  setPointerCapture() {}
}

/** Dispatches an event of `type` carrying `fields`; returns it so a test can read defaultPrevented. */
function fire(canvas: StandInCanvas, type: string, fields: Record<string, unknown> = {}) {
  const event = Object.assign(new Event(type, { cancelable: true }), fields);
  canvas.dispatchEvent(event);
  return event;
}
const mouse = { pointerId: 1, pointerType: "mouse", button: 0 };
const finger = { pointerId: 2, pointerType: "touch", button: 0 };

// A 20 m square hall with a serving station 5 m ahead of the spawn point. Its trigger reaches
// 2 m around it, and it has a surface so it can be focused.
const manifest: SceneManifest = {
  version: 1,
  id: "nav-test",
  splats: [],
  splatRender: { antialiased: true, maxSh: { desktop: 0, phone: 0 } },
  cutouts: [],
  models: [],
  anchors: [
    {
      id: "grill",
      type: "station",
      position: [0, 1.6, -5],
      quaternion: [0, 0, 0, 1],
      surface: { width: 1, depth: 1 },
      trigger: { radius: 2 },
    },
  ],
  views: [{ id: "corner", pose: { x: 6, z: 6, yaw: -3, pitch: 0.2 } }],
  nav: {
    eyeHeight: 1.6,
    radius: 0.3,
    walkable: [
      [
        [-10, -10],
        [10, -10],
        [10, 10],
        [-10, 10],
      ],
    ],
    obstacles: [],
    spawn: { x: 0, z: 0, yaw: 0, pitch: 0 },
  },
};

let canvas: StandInCanvas;
let camera: PerspectiveCamera;
let nav: Navigation;
/** Every zone and focus nav announced, in order. */
let announced: { zone: (string | null)[]; focus: (string | null)[] };

/** Spawn facing yaw 0 (along -Z, towards the grill) unless a test says otherwise. */
function setUp(spawn = { x: 0, z: 0, yaw: 0, pitch: 0 }) {
  canvas = new StandInCanvas();
  camera = new PerspectiveCamera();
  nav = new Navigation(canvas as unknown as HTMLCanvasElement, camera, {
    ...manifest,
    nav: { ...manifest.nav, spawn },
  });
  announced = { zone: [], focus: [] };
  nav.on("zone", (zone) => announced.zone.push(zone));
  nav.on("focus", (focus) => announced.focus.push(focus));
}
beforeEach(() => setUp());

/** Runs `frames` frames of `dt` seconds each. */
function run(frames: number, dt = 0.016) {
  for (let i = 0; i < frames; i++) nav.update(dt);
}

describe("keyboard", () => {
  test("keys do nothing until the canvas is focused", () => {
    fire(canvas, "keydown", { code: "KeyW" });
    run(60);
    expect(nav.pose).toMatchObject({ x: 0, z: 0 });

    canvas.focus();
    fire(canvas, "keydown", { code: "KeyW" });
    run(60);
    expect(nav.pose.z).toBeLessThan(0);
  });

  test("holding W walks along the heading at 1.6 m/s, integrated from dt alone", () => {
    canvas.focus();
    fire(canvas, "keydown", { code: "KeyW" });
    run(50); // 0.8 s
    expect(nav.pose.x).toBeCloseTo(0, 9);
    expect(nav.pose.z).toBeCloseTo(-1.6 * 0.8, 9);
  });

  test("the camera sits at eye height over the pose and looks along -Z at yaw 0", () => {
    canvas.focus();
    fire(canvas, "keydown", { code: "ArrowUp" });
    run(10);
    expect(camera.position.x).toBeCloseTo(nav.pose.x, 9);
    expect(camera.position.y).toBe(1.6);
    expect(camera.position.z).toBeCloseTo(nav.pose.z, 9);
    const looking = camera.getWorldDirection(camera.position.clone());
    expect(looking.x).toBeCloseTo(0, 9);
    expect(looking.y).toBeCloseTo(0, 9);
    expect(looking.z).toBeCloseTo(-1, 9);
  });

  test.each([
    ["D strafes right, towards +X", "KeyD", 1.6, 0],
    ["A strafes left, towards -X", "KeyA", -1.6, 0],
    ["S walks backwards, towards +Z", "KeyS", 0, 1.6],
  ])("%s", (_name, code, dx, dz) => {
    canvas.focus();
    fire(canvas, "keydown", { code });
    run(50, 0.02); // 1 s
    expect(nav.pose.x).toBeCloseTo(dx, 9);
    expect(nav.pose.z).toBeCloseTo(dz, 9);
  });

  test("W and D together walk diagonally no faster than W alone", () => {
    canvas.focus();
    fire(canvas, "keydown", { code: "KeyW" });
    fire(canvas, "keydown", { code: "KeyD" });
    run(50, 0.02);
    expect(Math.hypot(nav.pose.x, nav.pose.z)).toBeCloseTo(1.6, 9);
  });

  test("the left arrow turns left at 1.8 rad/s", () => {
    canvas.focus();
    fire(canvas, "keydown", { code: "ArrowLeft" });
    run(25); // 0.4 s
    expect(nav.pose.yaw).toBeCloseTo(1.8 * 0.4, 9);
    expect(nav.pose).toMatchObject({ x: 0, z: 0 });
  });

  test("arrow keys are kept from scrolling the page; other keys are left alone", () => {
    canvas.focus();
    expect(fire(canvas, "keydown", { code: "ArrowDown" }).defaultPrevented).toBe(true);
    expect(fire(canvas, "keydown", { code: "KeyQ" }).defaultPrevented).toBe(false);
  });

  test("releasing a key stops the walk", () => {
    canvas.focus();
    fire(canvas, "keydown", { code: "KeyW" });
    run(10);
    fire(canvas, "keyup", { code: "KeyW" });
    const z = nav.pose.z;
    run(10);
    expect(nav.pose.z).toBe(z);
  });

  test("Esc releases focus, and losing focus lets go of held keys", () => {
    canvas.focus();
    fire(canvas, "keydown", { code: "KeyW" });
    fire(canvas, "keydown", { code: "Escape" });
    expect(canvas.ownerDocument.activeElement).toBeNull();
    run(10);
    expect(nav.pose.z).toBe(0);
  });

  test("touch-action is none only while the canvas is focused", () => {
    expect(canvas.style.touchAction).toBe("");
    canvas.focus();
    expect(canvas.style.touchAction).toBe("none");
    canvas.blur();
    expect(canvas.style.touchAction).toBe("");
  });
});

describe("mouse", () => {
  test("pressing the canvas focuses it", () => {
    fire(canvas, "pointerdown", { ...mouse, clientX: 100, clientY: 100 });
    expect(canvas.ownerDocument.activeElement).toBe(canvas);
  });

  test("a press that travels under 5 px is a click and does not turn the view", () => {
    fire(canvas, "pointerdown", { ...mouse, clientX: 100, clientY: 100 });
    fire(canvas, "pointermove", { ...mouse, clientX: 103, clientY: 103 });
    fire(canvas, "pointerup", { ...mouse, clientX: 103, clientY: 103 });
    run(1);
    expect(nav.pose).toMatchObject({ yaw: 0, pitch: 0 });
  });

  test("dragging looks 0.003 rad per pixel: right turns right, up looks up", () => {
    fire(canvas, "pointerdown", { ...mouse, clientX: 100, clientY: 100 });
    fire(canvas, "pointermove", { ...mouse, clientX: 103, clientY: 100 }); // under 5 px: not yet
    fire(canvas, "pointermove", { ...mouse, clientX: 150, clientY: 80 });
    run(1);
    expect(nav.pose.yaw).toBeCloseTo(-0.003 * 50, 9);
    expect(nav.pose.pitch).toBeCloseTo(0.003 * 20, 9);
  });

  test("pitch stops at 60°", () => {
    fire(canvas, "pointerdown", { ...mouse, clientX: 0, clientY: 1000 });
    fire(canvas, "pointermove", { ...mouse, clientX: 0, clientY: 0 });
    run(1);
    expect(nav.pose.pitch).toBeCloseTo(Math.PI / 3, 9);
  });

  test("moving without a button down does not look", () => {
    fire(canvas, "pointermove", { ...mouse, clientX: 300, clientY: 300 });
    run(1);
    expect(nav.pose).toMatchObject({ yaw: 0, pitch: 0 });
  });

  test("the wheel walks only while focused, and only then keeps the page from scrolling", () => {
    const unfocused = fire(canvas, "wheel", { deltaY: -100, deltaMode: 0 });
    run(1);
    expect(unfocused.defaultPrevented).toBe(false);
    expect(nav.pose.z).toBe(0);

    canvas.focus();
    const focused = fire(canvas, "wheel", { deltaY: -50, deltaMode: 0 }); // wheel up
    run(1);
    expect(focused.defaultPrevented).toBe(true);
    expect(nav.pose.z).toBeCloseTo(-0.2, 9);
  });
});

describe("touch", () => {
  test("a tap does not move or turn", () => {
    fire(canvas, "pointerdown", { ...finger, clientX: 200, clientY: 400 });
    fire(canvas, "pointermove", { ...finger, clientX: 206, clientY: 392 }); // inside the dead zone
    run(10);
    fire(canvas, "pointerup", { ...finger, clientX: 206, clientY: 392 });
    expect(nav.pose).toMatchObject({ x: 0, z: 0, yaw: 0 });
  });

  test("a finger held above the touch-down point walks forward; to the right, turns right", () => {
    fire(canvas, "pointerdown", { ...finger, clientX: 200, clientY: 400 });
    fire(canvas, "pointermove", { ...finger, clientX: 200, clientY: 300 }); // 100 px up: full speed
    run(50, 0.02);
    expect(nav.pose.z).toBeCloseTo(-1.6, 9);

    fire(canvas, "pointermove", { ...finger, clientX: 300, clientY: 400 }); // 100 px right
    run(25);
    expect(nav.pose.yaw).toBeCloseTo(-1.8 * 0.4, 9);

    fire(canvas, "pointerup", { ...finger, clientX: 300, clientY: 400 });
    const after = { ...nav.pose };
    run(10);
    expect(nav.pose).toEqual(after);
  });

  test("a second finger is ignored", () => {
    fire(canvas, "pointerdown", { ...finger, clientX: 200, clientY: 400 });
    fire(canvas, "pointerdown", { ...finger, pointerId: 3, clientX: 50, clientY: 50 });
    fire(canvas, "pointermove", { ...finger, pointerId: 3, clientX: 50, clientY: 400 });
    run(10);
    expect(nav.pose).toMatchObject({ x: 0, z: 0, yaw: 0 });
  });
});

describe("collision", () => {
  test("walking into a wall stops at the player's radius from it", () => {
    setUp({ x: 0, z: -9, yaw: 0, pitch: 0 }); // 1 m from the -Z wall, facing it
    canvas.focus();
    fire(canvas, "keydown", { code: "KeyW" });
    run(100);
    expect(nav.pose.z).toBeGreaterThanOrEqual(-10 + 0.3 - 1e-9);
    expect(nav.pose.z).toBeLessThan(-9.6);
  });
});

describe("zone and focus", () => {
  test("walking up to the grill sets zone and focus; walking away clears them", () => {
    canvas.focus();
    fire(canvas, "keydown", { code: "KeyW" });
    run(10);
    expect(nav).toMatchObject({ zone: null, focus: null }); // 4.8 m away: too far
    expect(announced).toEqual({ zone: [], focus: [] });

    run(110); // about 3 m further: 1.9 m from the grill
    expect(nav).toMatchObject({ zone: "grill", focus: "grill" });
    expect(announced).toEqual({ zone: ["grill"], focus: ["grill"] });

    fire(canvas, "keyup", { code: "KeyW" });
    fire(canvas, "keydown", { code: "KeyS" });
    run(200);
    expect(nav).toMatchObject({ zone: null, focus: null });
    expect(announced).toEqual({ zone: ["grill", null], focus: ["grill", null] });
  });

  test("turning away clears focus but not zone", () => {
    setUp({ x: 0, z: -3.5, yaw: 0, pitch: 0 });
    nav.update(0.016);
    expect(nav).toMatchObject({ zone: "grill", focus: "grill" });
    canvas.focus();
    fire(canvas, "keydown", { code: "ArrowLeft" });
    run(20); // about 33°
    expect(nav).toMatchObject({ zone: "grill", focus: null });
    expect(announced).toEqual({ zone: ["grill"], focus: ["grill", null] });
  });
});

describe("flyTo", () => {
  test("flies to a view over its duration and ends exactly on the view's pose", () => {
    nav.flyTo("corner", 1000);

    clock.advance(0);
    clock.advance(500);
    expect(nav.pose.x).toBeGreaterThan(0);
    expect(nav.pose.x).toBeLessThan(6);

    clock.advance(500);
    clock.advance(0); // d3 fires "end" on the tick after the last value
    expect(nav.pose.x).toBeCloseTo(6, 9);
    expect(nav.pose.z).toBeCloseTo(6, 9);
    expect(nav.pose.yaw).toBeCloseTo(-3, 9);
    expect(nav.pose.pitch).toBeCloseTo(0.2, 9);
    expect(camera.position.x).toBeCloseTo(6, 9); // the camera follows without an update()
  });

  test("turns the short way round", () => {
    setUp({ x: 0, z: 0, yaw: 3, pitch: 0 });
    nav.flyTo({ x: 0, z: 0, yaw: -3, pitch: 0 }, 1000);
    clock.advance(0);
    clock.advance(500);
    // From 3 to -3 rad the short way passes through ±π, not through 0.
    expect(Math.abs(nav.pose.yaw)).toBeGreaterThan(3);
  });

  test("an unknown view id throws, naming it", () => {
    expect(() => nav.flyTo("nowhere")).toThrow(/nowhere/);
  });

  test("movement input cancels a guided move", () => {
    nav.flyTo("corner", 1000);
    clock.advance(0);
    clock.advance(300);
    canvas.focus();
    fire(canvas, "keydown", { code: "ArrowLeft" });
    nav.update(0.016);

    fire(canvas, "keyup", { code: "ArrowLeft" });
    const stopped = { ...nav.pose };
    clock.advance(1000);
    expect(nav.pose).toEqual(stopped);
  });

  test("a second flyTo replaces the first", () => {
    nav.flyTo("corner", 1000);
    clock.advance(0);
    clock.advance(300);
    nav.flyTo({ x: -5, z: 0, yaw: 0, pitch: 0 }, 1000);
    clock.advance(0);
    clock.advance(500);
    clock.advance(500);
    clock.advance(0);
    expect(nav.pose.x).toBeCloseTo(-5, 9);
  });
});

test("dispose removes the listeners", () => {
  nav.dispose();
  canvas.focus();
  fire(canvas, "keydown", { code: "KeyW" });
  run(10);
  expect(nav.pose.z).toBe(0);
});
