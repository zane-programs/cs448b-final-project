import * as THREE from "three";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Pose, SceneManifest } from "../../../lib/render/Manifest";
import { Walk } from "../../../lib/walk/Walk";
import { SceneDocument } from "../../../lib/world/SceneDocument";
import type { SceneSelection } from "../../../lib/world/SceneNode";
import { useD3Clock } from "../../helpers/d3-clock";

const clock = useD3Clock();

/** The few members of a canvas that Walk.ts uses, on Node's own EventTarget. */
class StandInCanvas extends EventTarget {
  focused = false;
  focus() {
    this.focused = true;
  }
  setPointerCapture() {}
}

/** Dispatches an event of `type` carrying `fields`; returns it so a test can read defaultPrevented. */
function fire(target: EventTarget, type: string, fields: Record<string, unknown> = {}) {
  const event = new Event(type, { cancelable: true });
  // defineProperty, because `target` is a getter on Event that plain assignment cannot replace.
  for (const [name, value] of Object.entries(fields)) Object.defineProperty(event, name, { value });
  target.dispatchEvent(event);
  return event;
}
const mouse = { pointerId: 1, pointerType: "mouse", button: 0 };
const finger = { pointerId: 2, pointerType: "touch", button: 0 };

// Where the keyboard focus is when a key is pressed: only `closest` is asked of it.
/** The 3D view itself has the focus (the canvas, or a mark's twin). */
const onTheView = { closest: (selector: string) => (selector === "[data-d3s-view]" ? {} : null) };
/** A button in a panel has the focus: it uses neither arrows nor letters. */
const onAButton = { closest: () => null };
/** A text field has the focus: it uses the arrow keys itself. */
const inATextField = {
  closest: (selector: string) => (selector.includes("textarea") ? {} : null),
};

// A 20 m square hall with a serving station 5 m ahead of the spawn point. Its trigger reaches
// 2 m around it, and it has a surface so it can be faced.
const manifest: SceneManifest = {
  version: 1,
  id: "walk-test",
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
let view: EventTarget;
let keys: EventTarget;
let camera: THREE.PerspectiveCamera;
let walk: Walk;
/** The <camera> node, as a scene has it. */
let cameraNode: SceneSelection;
/** Everything the walk announced, in order. */
let announced: { move: Pose[]; zone: (string | null)[]; facing: (string | null)[] };

/** Spawn facing yaw 0 (along -Z, towards the grill) unless a test says otherwise. */
function setUp(spawn = { x: 0, z: 0, yaw: 0, pitch: 0 }) {
  canvas = new StandInCanvas();
  view = new EventTarget();
  keys = new EventTarget();
  camera = new THREE.PerspectiveCamera();
  walk = new Walk({
    canvas: canvas as unknown as HTMLCanvasElement,
    focus: canvas,
    view: view as unknown as HTMLElement,
    keys,
    camera,
    manifest: { ...manifest, nav: { ...manifest.nav, spawn } },
  });
  const world = new SceneDocument(new THREE.Group(), { camera });
  world.walk = walk;
  cameraNode = world.selection.append<Element>("camera");
  walk.connect(cameraNode);

  announced = { move: [], zone: [], facing: [] };
  walk.on("move", (pose) => announced.move.push({ ...pose }));
  walk.on("zone", (zone) => announced.zone.push(zone));
  walk.on("facing", (facing) => announced.facing.push(facing));
}
beforeEach(() => setUp());
afterEach(() => walk.dispose());

/** Runs `frames` frames of `dt` seconds each. */
function run(frames: number, dt = 0.016) {
  for (let i = 0; i < frames; i++) walk.update(dt);
}
const press = (code: string, target: object = onTheView) => fire(keys, "keydown", { code, target });
const release = (code: string) => fire(keys, "keyup", { code });

describe("keyboard", () => {
  test("arrow keys walk wherever the focus is, including on a button", () => {
    press("ArrowUp", onAButton);
    run(60);
    expect(walk.pose().z).toBeLessThan(0);
  });

  test("letter keys walk only while the 3D view has the focus", () => {
    press("KeyW", onAButton);
    run(60);
    expect(walk.pose()).toMatchObject({ x: 0, z: 0 });

    press("KeyW", onTheView);
    run(60);
    expect(walk.pose().z).toBeLessThan(0);
  });

  test("arrow keys are left to a control that uses them", () => {
    const event = press("ArrowUp", inATextField);
    run(60);
    expect(event.defaultPrevented).toBe(false);
    expect(walk.pose()).toMatchObject({ x: 0, z: 0 });
  });

  test("holding W walks along the heading at 1.6 m/s, integrated from dt alone", () => {
    press("KeyW");
    run(50); // 0.8 s
    expect(walk.pose().x).toBeCloseTo(0, 9);
    expect(walk.pose().z).toBeCloseTo(-1.6 * 0.8, 9);
  });

  test("the camera sits at eye height over the pose and looks along -Z at yaw 0", () => {
    press("ArrowUp");
    run(10);
    expect(camera.position.x).toBeCloseTo(walk.pose().x, 9);
    expect(camera.position.y).toBe(1.6);
    expect(camera.position.z).toBeCloseTo(walk.pose().z, 9);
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
    press(code);
    run(50, 0.02); // 1 s
    expect(walk.pose().x).toBeCloseTo(dx, 9);
    expect(walk.pose().z).toBeCloseTo(dz, 9);
  });

  test("W and D together walk diagonally no faster than W alone", () => {
    press("KeyW");
    press("KeyD");
    run(50, 0.02);
    expect(Math.hypot(walk.pose().x, walk.pose().z)).toBeCloseTo(1.6, 9);
  });

  test("the left arrow turns left at 1.8 rad/s", () => {
    press("ArrowLeft");
    run(25); // 0.4 s
    expect(walk.pose().yaw).toBeCloseTo(1.8 * 0.4, 9);
    expect(walk.pose()).toMatchObject({ x: 0, z: 0 });
  });

  test("a key the walk takes is kept from scrolling; other keys are left alone", () => {
    expect(press("ArrowDown").defaultPrevented).toBe(true);
    expect(press("KeyQ").defaultPrevented).toBe(false);
  });

  test("a key held with ⌘, Ctrl or Alt is the browser's shortcut, not a step", () => {
    const event = fire(keys, "keydown", { code: "ArrowLeft", target: onTheView, metaKey: true });
    run(10);
    expect(event.defaultPrevented).toBe(false);
    expect(walk.pose().yaw).toBe(0);
  });

  test("releasing a key stops the walk", () => {
    press("KeyW");
    run(10);
    release("KeyW");
    const z = walk.pose().z;
    run(10);
    expect(walk.pose().z).toBe(z);
  });

  test("when the window loses focus, held keys are let go", () => {
    press("ArrowUp");
    fire(keys, "blur");
    run(10);
    expect(walk.pose().z).toBe(0);
  });

  test("while disabled (the start screen is up) keys, drags and the wheel do nothing", () => {
    walk.enabled = false;
    press("ArrowUp");
    fire(canvas, "pointerdown", { ...mouse, clientX: 100, clientY: 100 });
    fire(canvas, "pointermove", { ...mouse, clientX: 200, clientY: 100 });
    const wheel = fire(view, "wheel", { deltaY: -100, deltaMode: 0 });
    run(10);
    expect(walk.pose()).toEqual({ x: 0, z: 0, yaw: 0, pitch: 0 });
    expect(wheel.defaultPrevented).toBe(false);
  });

  test("opening a modal cancels held and queued input, including a guided move", () => {
    cameraNode.transition().duration(1000).call(walk.to, "corner");
    clock.advance(0);
    clock.advance(100);
    press("ArrowUp");
    fire(view, "wheel", { deltaY: -50, deltaMode: 0 });
    fire(canvas, "pointerdown", { ...mouse, clientX: 0, clientY: 0 });
    fire(canvas, "pointermove", { ...mouse, clientX: 100, clientY: 0 });
    const before = { ...walk.pose() };
    walk.enabled = false;
    clock.advance(1000);
    run(10);
    expect(walk.pose()).toEqual(before);
    walk.enabled = true;
    fire(canvas, "pointermove", { ...mouse, clientX: 200, clientY: 0 });
    run(10);
    expect(walk.pose()).toEqual(before);
  });

  test("hold() walks as a held key does: what the on-screen move buttons call", () => {
    walk.hold("ArrowUp", true);
    run(50);
    walk.hold("ArrowUp", false);
    const z = walk.pose().z;
    run(10);
    expect(z).toBeCloseTo(-1.6 * 0.8, 9);
    expect(walk.pose().z).toBe(z);
  });
});

describe("mouse", () => {
  test("pressing the scene gives it the keyboard focus", () => {
    fire(canvas, "pointerdown", { ...mouse, clientX: 100, clientY: 100 });
    expect(canvas.focused).toBe(true);
  });

  test("a press that travels under 5 px is a click and does not turn the view", () => {
    fire(canvas, "pointerdown", { ...mouse, clientX: 100, clientY: 100 });
    fire(canvas, "pointermove", { ...mouse, clientX: 103, clientY: 103 });
    fire(canvas, "pointerup", { ...mouse, clientX: 103, clientY: 103 });
    run(1);
    expect(walk.pose()).toMatchObject({ yaw: 0, pitch: 0 });
  });

  test("dragging looks 0.003 rad per pixel: right turns right, up looks up", () => {
    fire(canvas, "pointerdown", { ...mouse, clientX: 100, clientY: 100 });
    fire(canvas, "pointermove", { ...mouse, clientX: 103, clientY: 100 }); // under 5 px: not yet
    fire(canvas, "pointermove", { ...mouse, clientX: 150, clientY: 80 });
    run(1);
    expect(walk.pose().yaw).toBeCloseTo(-0.003 * 50, 9);
    expect(walk.pose().pitch).toBeCloseTo(0.003 * 20, 9);
  });

  test("pitch stops at 60°", () => {
    fire(canvas, "pointerdown", { ...mouse, clientX: 0, clientY: 1000 });
    fire(canvas, "pointermove", { ...mouse, clientX: 0, clientY: 0 });
    run(1);
    expect(walk.pose().pitch).toBeCloseTo(Math.PI / 3, 9);
  });

  test("moving without a button down does not look", () => {
    fire(canvas, "pointermove", { ...mouse, clientX: 300, clientY: 300 });
    run(1);
    expect(walk.pose()).toMatchObject({ yaw: 0, pitch: 0 });
  });

  test("the wheel walks, and is kept from scrolling anything", () => {
    const event = fire(view, "wheel", { deltaY: -50, deltaMode: 0 }); // wheel up
    run(1);
    expect(event.defaultPrevented).toBe(true);
    expect(walk.pose().z).toBeCloseTo(-0.2, 9);
  });

  test("Ctrl-wheel and trackpad pinch stay available for browser zoom", () => {
    const event = fire(view, "wheel", { deltaY: -50, deltaMode: 0, ctrlKey: true });
    run(1);
    expect(event.defaultPrevented).toBe(false);
    expect(walk.pose().z).toBe(0);
  });

  test("the wheel over a pane that scrolls itself is left to that pane", () => {
    // What the browser would report for a list taller than its box, with overflow: auto.
    const pane = { scrollHeight: 500, clientHeight: 100, parentElement: view, overflowY: "auto" };
    vi.stubGlobal("getComputedStyle", (element: { overflowY: string }) => element);
    const event = fire(view, "wheel", { deltaY: -50, deltaMode: 0, target: pane });
    run(1);
    vi.unstubAllGlobals();
    expect(event.defaultPrevented).toBe(false);
    expect(walk.pose().z).toBe(0);
  });
});

describe("touch", () => {
  test("a tap does not move or turn", () => {
    fire(canvas, "pointerdown", { ...finger, clientX: 200, clientY: 400 });
    fire(canvas, "pointermove", { ...finger, clientX: 206, clientY: 392 }); // inside the dead zone
    run(10);
    fire(canvas, "pointerup", { ...finger, clientX: 206, clientY: 392 });
    expect(walk.pose()).toMatchObject({ x: 0, z: 0, yaw: 0 });
  });

  test("a finger held above the touch-down point walks forward; to the right, turns right", () => {
    fire(canvas, "pointerdown", { ...finger, clientX: 200, clientY: 400 });
    fire(canvas, "pointermove", { ...finger, clientX: 200, clientY: 300 }); // 100 px up: full speed
    run(50, 0.02);
    expect(walk.pose().z).toBeCloseTo(-1.6, 9);

    fire(canvas, "pointermove", { ...finger, clientX: 300, clientY: 400 }); // 100 px right
    run(25);
    expect(walk.pose().yaw).toBeCloseTo(-1.8 * 0.4, 9);

    fire(canvas, "pointerup", { ...finger, clientX: 300, clientY: 400 });
    const after = { ...walk.pose() };
    run(10);
    expect(walk.pose()).toEqual(after);
  });

  test("a second finger is ignored", () => {
    fire(canvas, "pointerdown", { ...finger, clientX: 200, clientY: 400 });
    fire(canvas, "pointerdown", { ...finger, pointerId: 3, clientX: 50, clientY: 50 });
    fire(canvas, "pointermove", { ...finger, pointerId: 3, clientX: 50, clientY: 400 });
    run(10);
    expect(walk.pose()).toMatchObject({ x: 0, z: 0, yaw: 0 });
  });
});

describe("collision", () => {
  test("walking into a wall stops at the reader's radius from it", () => {
    setUp({ x: 0, z: -9, yaw: 0, pitch: 0 }); // 1 m from the -Z wall, facing it
    press("ArrowUp");
    run(100);
    expect(walk.pose().z).toBeGreaterThanOrEqual(-10 + 0.3 - 1e-9);
    expect(walk.pose().z).toBeLessThan(-9.6);
  });
});

describe("what the walk announces", () => {
  test('"move" follows every change of pose and says nothing while the reader stands still', () => {
    run(5);
    expect(announced.move).toEqual([]);

    press("ArrowUp");
    run(3);
    release("ArrowUp");
    run(5);
    expect(announced.move).toHaveLength(3);
    expect(announced.move.at(-1)).toEqual(walk.pose());
  });

  test("walking up to the grill sets zone and facing; walking away clears them", () => {
    press("ArrowUp");
    run(10);
    expect([walk.zone(), walk.facing()]).toEqual([null, null]); // 4.8 m away: too far
    expect(announced).toMatchObject({ zone: [], facing: [] });

    run(110); // about 3 m further: 1.9 m from the grill
    expect([walk.zone(), walk.facing()]).toEqual(["grill", "grill"]);
    expect(announced).toMatchObject({ zone: ["grill"], facing: ["grill"] });

    release("ArrowUp");
    press("ArrowDown");
    run(200);
    expect([walk.zone(), walk.facing()]).toEqual([null, null]);
    expect(announced).toMatchObject({ zone: ["grill", null], facing: ["grill", null] });
  });

  test("turning away clears facing but not zone", () => {
    setUp({ x: 0, z: -3.5, yaw: 0, pitch: 0 });
    walk.update(0.016);
    expect([walk.zone(), walk.facing()]).toEqual(["grill", "grill"]);
    press("ArrowLeft");
    run(20); // about 33°
    expect([walk.zone(), walk.facing()]).toEqual(["grill", null]);
    expect(announced).toMatchObject({ zone: ["grill"], facing: ["grill", null] });
  });

  test("a listener under its own name can be removed without touching the others", () => {
    const heard: (string | null)[] = [];
    walk.on("zone.extra", (zone) => heard.push(zone));
    walk.on("zone.extra", null);
    setUp({ x: 0, z: -3.5, yaw: 0, pitch: 0 });
    walk.update(0.016);
    expect(heard).toEqual([]);
    expect(announced.zone).toEqual(["grill"]);
  });
});

describe("sees", () => {
  test("a point ahead is in view; one behind, or far off to the side, is not", () => {
    camera.aspect = 1;
    camera.updateProjectionMatrix();
    expect(walk.sees([0, 1.6, -5])).toBe(true);
    expect(walk.sees([0, 1.6, 5])).toBe(false);
    expect(walk.sees([50, 1.6, -5])).toBe(false);
  });
});

describe("guided moves: walk.to through the <camera> node", () => {
  test("a transition moves to a view over its duration and ends exactly on the view's pose", () => {
    cameraNode.transition().duration(1000).call(walk.to, "corner");

    clock.advance(0);
    clock.advance(500);
    expect(walk.pose().x).toBeGreaterThan(0);
    expect(walk.pose().x).toBeLessThan(6);

    clock.advance(500);
    clock.advance(0); // d3 fires "end" on the tick after the last value
    expect(walk.pose().x).toBeCloseTo(6, 9);
    expect(walk.pose().z).toBeCloseTo(6, 9);
    expect(walk.pose().yaw).toBeCloseTo(-3, 9);
    expect(walk.pose().pitch).toBeCloseTo(0.2, 9);
    expect(camera.position.x).toBeCloseTo(6, 9); // the camera follows without an update()
  });

  test("without a transition it jumps at once", () => {
    cameraNode.call(walk.to, { x: 2, z: 3, yaw: 1, pitch: 0 });
    expect(walk.pose()).toEqual({ x: 2, z: 3, yaw: 1, pitch: 0 });
  });

  test("it turns the short way round", () => {
    setUp({ x: 0, z: 0, yaw: 3, pitch: 0 });
    cameraNode.transition().duration(1000).call(walk.to, { x: 0, z: 0, yaw: -3, pitch: 0 });
    clock.advance(0);
    clock.advance(500);
    // From 3 to -3 rad the short way passes through ±π, not through 0.
    expect(Math.abs(walk.pose().yaw)).toBeGreaterThan(3);
  });

  test("an unknown view id throws, naming it and the views there are", () => {
    expect(() => cameraNode.call(walk.to, "nowhere")).toThrow(/"nowhere".*corner/);
  });

  test("walking input stops a guided move where it is", () => {
    cameraNode.transition().duration(1000).call(walk.to, "corner");
    clock.advance(0);
    clock.advance(300);
    press("ArrowLeft");
    walk.update(0.016);

    release("ArrowLeft");
    const stopped = { ...walk.pose() };
    clock.advance(1000);
    expect(walk.pose()).toEqual(stopped);
  });

  test("a second move replaces the first", () => {
    cameraNode.transition().duration(1000).call(walk.to, "corner");
    clock.advance(0);
    clock.advance(300);
    cameraNode.transition().duration(1000).call(walk.to, { x: -5, z: 0, yaw: 0, pitch: 0 });
    clock.advance(0);
    clock.advance(500);
    clock.advance(500);
    clock.advance(0);
    expect(walk.pose().x).toBeCloseTo(-5, 9);
  });

  test("a guided move is announced as movement, like a walked one", () => {
    cameraNode.transition().duration(1000).call(walk.to, "corner");
    clock.advance(0);
    clock.advance(500);
    walk.update(0.016);
    expect(announced.move).toHaveLength(1);
  });
});

describe("the <camera> node's attributes are the pose", () => {
  test("they read the pose, and setting or transitioning one moves the reader", () => {
    expect(cameraNode.attr("x")).toBe("0");
    cameraNode.attr("x", 2).attr("yaw", 0.5);
    expect(walk.pose()).toMatchObject({ x: 2, yaw: 0.5 });
    expect(camera.position.x).toBe(2);

    cameraNode.transition().duration(100).attr("z", 4);
    clock.advance(0);
    clock.advance(100);
    expect(walk.pose().z).toBeCloseTo(4, 9);
  });

  test("fov is the camera's field of view in degrees", () => {
    cameraNode.attr("fov", 40);
    expect(camera.fov).toBe(40);
    expect(cameraNode.attr("fov")).toBe("40");
  });
});

test("dispose removes the listeners", () => {
  walk.dispose();
  press("ArrowUp");
  run(10);
  expect(walk.pose().z).toBe(0);
});
