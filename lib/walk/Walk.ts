// The walk behaviour: input, movement, zone and facing, guided moves (agents/d3-scene.md §5.3, §8).
//
// It is shaped like d3.zoom(): it listens for input, announces events through .on(), and offers a
// function, walk.to, for selection.call() and transition.call().
//
// How this file reads: the event listeners only record what the reader is asking for, the
// "intent" (keys held, mouse-drag pixels, wheel distance, the finger's offset). update(dt), called
// once per frame, turns that intent into a new pose, checks it against the floor plan, writes the
// camera, and announces "move", "zone" and "facing" when they change.
//
// Who gets which input (§8): the scene fills the window and the page never scrolls, so input goes
// to the walk unless something else plainly needs it.
//   - Arrow keys walk from anywhere, except while a control that uses arrows has focus.
//   - W A S D walk only while the 3D view itself has focus (WCAG 2.1.4: a shortcut made of a
//     letter alone must not be active everywhere).
//   - The wheel walks, except over an element that scrolls itself.
//
// Clicks on scene nodes are not handled here: ScenePointer.ts listens on the same canvas. Nothing
// here calls preventDefault or stopPropagation on pointer events, so both files see every press.
// A press that travels less than CLICK_SLOP_PX is a click there and does not turn the view here;
// one that travels further turns the view here and is not a click there.

import { type Dispatch, dispatch, type Selection, type Transition } from "d3";
import { type PerspectiveCamera, Vector3 } from "three";
import type { Pose, SceneManifest, Vec2, Vec3 } from "../render/Manifest";
import type { PoseStore } from "../world/SceneDocument";
import {
  clampPitch,
  focusOf,
  moveWithCollision,
  shortestArc,
  touchAxis,
  wrapAngle,
  zoneAt,
} from "./walk-math";

const WALK_SPEED = 1.6; // m/s, for walking and strafing
const TURN_SPEED = 1.8; // rad/s
const LOOK_PER_PX = 0.003; // radians per CSS pixel of mouse drag
const WHEEL_METRES_PER_PX = 0.004; // one notch of a mouse wheel (about 100 px) walks 0.4 m
// One fast spin of the wheel must not carry the reader through a thin obstacle in a single frame,
// because collision only tests where the reader lands.
const WHEEL_MAX_STEP = 0.25; // metres per frame
/** A press and release that travel less than this are a click, not a drag. */
export const CLICK_SLOP_PX = 5;

// Each movement key as [forward, right, turn left]. event.code names the physical key, so W A S D
// stay in the same place on any keyboard layout.
const MOVE_KEYS = new Map<string, readonly [number, number, number]>([
  ["ArrowUp", [1, 0, 0]],
  ["ArrowDown", [-1, 0, 0]],
  ["ArrowLeft", [0, 0, 1]],
  ["ArrowRight", [0, 0, -1]],
  ["KeyW", [1, 0, 0]],
  ["KeyS", [-1, 0, 0]],
  ["KeyA", [0, -1, 0]],
  ["KeyD", [0, 1, 0]],
]);

/** Controls that use the arrow keys themselves; the walk leaves the arrows to them. */
const USES_ARROWS = [
  "input:not([type=button]):not([type=checkbox]):not([type=submit]):not([type=reset])",
  "textarea",
  "select",
  "[contenteditable]",
  "[role=slider]",
  "[role=listbox]",
  "[role=menu]",
  "[role=radiogroup]",
  "[role=tablist]",
  ".d3s-scroll", // a pane that scrolls itself: the arrows scroll it while it has focus
].join(", ");

/** Where the letter keys walk: the layer that holds the marks' twins (lib/a11y/Twins.ts). */
const TAKES_LETTERS = "[data-d3s-view]";

/** The <camera> node as a selection. */
// biome-ignore lint/suspicious/noExplicitAny: d3's typings do not let one selection type stand in for another
type CameraSelection = Selection<any, any, any, any>;
/** What walk.to is called with: the <camera> node, or a transition on it. */
// biome-ignore lint/suspicious/noExplicitAny: as above
type CameraTarget = CameraSelection | Transition<any, any, any, any>;

/** A pointer followed from press to release. */
interface Press {
  id: number;
  touch: boolean;
  startX: number;
  startY: number;
  lastX: number;
  lastY: number;
  dragging: boolean;
}

/** What Walk needs from the page. The browser's own objects fit; tests pass stand-ins. */
export interface WalkParts {
  /** Receives drags and touches. */
  canvas: HTMLCanvasElement;
  /** What gets the keyboard focus when the scene is pressed: the element W A S D work on. */
  focus: { focus(options?: FocusOptions): void };
  /** The element the scene fills: wheel events anywhere in it are considered. */
  view: HTMLElement;
  /** Receives keys wherever the focus is. In a browser, `window`. */
  keys: EventTarget;
  camera: PerspectiveCamera;
  manifest: SceneManifest;
}

const scratch = new Vector3();

/**
 * Walking and looking around one scene.
 *
 *   walk.on("move", (pose) => …)     whenever the reader's position or direction changes
 *   walk.on("zone", (id) => …)       the anchor whose trigger circle the reader is standing in
 *   walk.on("facing", (id) => …)     the anchor the reader is looking at
 *   walk.pose()                      { x, z, yaw, pitch }
 *
 *   camera.transition().duration(800).call(walk.to, "counter")    a guided move
 *   camera.call(walk.to, { x: 0, z: 1, yaw: 0, pitch: 0 })        a jump
 */
export class Walk implements PoseStore {
  /** False while something modal (the start screen) is in front: input is ignored. */
  private active = true;

  get enabled(): boolean {
    return this.active;
  }

  set enabled(value: boolean) {
    this.active = value;
    if (!value) {
      // A dialog can open in the middle of a press or guided move. Closing it must not resume
      // old input whose release may have gone to the dialog instead of the canvas.
      this.clearInput();
      this.cameraNode?.interrupt();
    }
  }

  private readonly parts: WalkParts;
  private readonly current: Pose;
  private readonly announced: Pose; // the pose listeners last heard about
  private currentZone: string | null = null;
  private currentFacing: string | null = null;
  private readonly events: Dispatch<object> = dispatch("move", "zone", "facing");
  /** The <camera> node, so that input can stop a guided move. Set by connect(). */
  private cameraNode: CameraSelection | null = null;

  // What the reader is asking for, collected by the listeners and used up by update().
  private readonly intent = {
    keys: new Set<string>(), // movement keys held down, by event.code
    lookX: 0, // mouse-drag pixels not yet turned into yaw and pitch
    lookY: 0,
    wheelMetres: 0, // wheel distance not yet walked
    stick: null as { dx: number; dy: number } | null, // finger offset from where it touched down
  };

  // The one pointer being followed, from press to release. A second finger is ignored.
  private press: Press | null = null;

  // One AbortController removes every listener in dispose().
  private readonly listening = new AbortController();

  constructor(parts: WalkParts) {
    this.parts = parts;
    const { spawn } = parts.manifest.nav;
    this.current = { ...spawn, pitch: clampPitch(spawn.pitch) };
    this.announced = { ...this.current };

    const { canvas, view, keys } = parts;
    const options = { signal: this.listening.signal };
    keys.addEventListener("keydown", this.onKeyDown, options);
    keys.addEventListener("keyup", this.onKeyUp, options);
    keys.addEventListener("blur", this.onBlur, options);
    canvas.addEventListener("pointerdown", this.onPointerDown, options);
    canvas.addEventListener("pointermove", this.onPointerMove, options);
    canvas.addEventListener("pointerup", this.onPointerUp, options);
    canvas.addEventListener("pointercancel", this.onPointerUp, options);
    // passive: false, or the browser ignores preventDefault() on wheel events.
    view.addEventListener("wheel", this.onWheel, { ...options, passive: false });

    this.writeCamera();
  }

  /** Listen for "move", "zone" or "facing", as on d3.zoom(): `.on("move.legend", null)` removes. */
  on(type: `move${string}`, listener: ((pose: Readonly<Pose>) => void) | null): this;
  on(
    type: `zone${string}` | `facing${string}`,
    listener: ((id: string | null) => void) | null,
  ): this;
  on(
    type: string,
    listener: ((pose: Readonly<Pose>) => void) | ((id: string | null) => void) | null,
  ): this {
    this.events.on(type, listener);
    return this;
  }

  /** Where the reader is and which way they face. */
  pose(): Readonly<Pose> {
    return this.current;
  }

  /** The id of the anchor whose trigger circle the reader is standing in, or null. */
  zone(): string | null {
    return this.currentZone;
  }

  /** The id of the anchor the reader is looking at, or null. */
  facing(): string | null {
    return this.currentFacing;
  }

  /** Whether a point of the world (metres) is inside what the reader can currently see. */
  sees(point: Vec3): boolean {
    const { camera } = this.parts;
    camera.updateMatrixWorld();
    scratch.set(point[0], point[1], point[2]).project(camera);
    // Projected, the view is the cube from -1 to 1; a point behind the eye lands beyond z = 1.
    return Math.abs(scratch.x) <= 1 && Math.abs(scratch.y) <= 1 && Math.abs(scratch.z) <= 1;
  }

  /** Changes some or all of the pose at once. The <camera> node's attributes end up here. */
  setPose(change: Partial<Pose>): void {
    const pose = this.current;
    if (change.x !== undefined) pose.x = change.x;
    if (change.z !== undefined) pose.z = change.z;
    if (change.yaw !== undefined) pose.yaw = wrapAngle(change.yaw);
    if (change.pitch !== undefined) pose.pitch = clampPitch(change.pitch);
    this.writeCamera();
  }

  /**
   * A guided move to a view named in scene.json, or to a pose. Call it through the <camera> node,
   * the way zoom.transform is called through the zoomed element:
   *
   *   camera.transition().duration(800).call(walk.to, "counter");   // animated
   *   camera.call(walk.to, "counter");                              // at once
   *
   * Unlike a plain .attr("yaw", …) it turns the short way round. Any walking input stops it.
   */
  readonly to = (target: CameraTarget, view: string | Pose): void => {
    const end = typeof view === "string" ? this.viewPose(view) : view;
    if (!("tween" in target)) {
      target.interrupt();
      this.setPose(end);
      return;
    }
    target.tween("walk.to", () => {
      // Read when the transition starts, not when it was scheduled: a delay may come first.
      const from = { ...this.current };
      const turn = shortestArc(from.yaw, end.yaw);
      const toPitch = clampPitch(end.pitch);
      return (t: number) =>
        this.setPose({
          x: from.x + (end.x - from.x) * t,
          z: from.z + (end.z - from.z) * t,
          yaw: from.yaw + turn * t,
          pitch: from.pitch + (toPitch - from.pitch) * t,
        });
    });
  };

  /** Tells the walk which node is the camera, so that input can interrupt a guided move on it. */
  connect(camera: CameraSelection): void {
    this.cameraNode = camera;
  }

  /**
   * Holds a movement key down or lets it go, as if the reader had: "ArrowUp", "ArrowDown",
   * "ArrowLeft", "ArrowRight". The on-screen move buttons use this.
   */
  hold(code: string, down: boolean): void {
    if (down && this.enabled) this.intent.keys.add(code);
    else this.intent.keys.delete(code);
  }

  // ---- Per frame: intent → pose → camera; then move, zone and facing

  update(dt: number): void {
    const { intent, current: pose } = this;
    const { manifest } = this.parts;
    let forward = 0;
    let right = 0;
    let turn = 0;
    for (const code of intent.keys) {
      const [f, r, t] = MOVE_KEYS.get(code) ?? [0, 0, 0];
      forward += f;
      right += r;
      turn += t;
    }
    // Walking diagonally (W and D together) is no faster than walking straight.
    const keyLength = Math.hypot(forward, right);
    if (keyLength > 1) [forward, right] = [forward / keyLength, right / keyLength];
    if (intent.stick) {
      forward -= touchAxis(intent.stick.dy); // finger above the touch-down point walks forward
      turn -= touchAxis(intent.stick.dx); // finger to the right turns right
    }

    const wheel = Math.max(-WHEEL_MAX_STEP, Math.min(WHEEL_MAX_STEP, intent.wheelMetres));
    const walk = forward * WALK_SPEED * dt + wheel;
    const strafe = right * WALK_SPEED * dt;
    // Dragging right or up looks right or up; positive yaw is a left turn.
    const yawChange = turn * TURN_SPEED * dt - intent.lookX * LOOK_PER_PX;
    const pitchChange = -intent.lookY * LOOK_PER_PX;
    intent.lookX = 0;
    intent.lookY = 0;
    intent.wheelMetres = 0;

    if (walk !== 0 || strafe !== 0 || yawChange !== 0 || pitchChange !== 0) {
      this.cameraNode?.interrupt(); // the reader takes over from a guided move
      pose.yaw = wrapAngle(pose.yaw + yawChange);
      pose.pitch = clampPitch(pose.pitch + pitchChange);
      // At yaw 0 forward is -Z and right is +X; both rotate with yaw.
      const sin = Math.sin(pose.yaw);
      const cos = Math.cos(pose.yaw);
      const to: Vec2 = [pose.x - sin * walk + cos * strafe, pose.z - cos * walk - sin * strafe];
      [pose.x, pose.z] = moveWithCollision([pose.x, pose.z], to, manifest.nav);
      this.writeCamera();
    }

    const zone = zoneAt([pose.x, pose.z], manifest.anchors, this.currentZone);
    const facing = focusOf(pose, manifest.nav.eyeHeight, manifest.anchors);
    const moved = !samePose(pose, this.announced);
    const zoneChanged = zone !== this.currentZone;
    const facingChanged = facing !== this.currentFacing;
    // All three are current before any is announced, so a listener for one can read the others.
    Object.assign(this.announced, pose);
    this.currentZone = zone;
    this.currentFacing = facing;
    if (moved) this.events.call("move", this, pose);
    if (zoneChanged) this.events.call("zone", this, zone);
    if (facingChanged) this.events.call("facing", this, facing);
  }

  private writeCamera(): void {
    const { camera, manifest } = this.parts;
    const pose = this.current;
    camera.position.set(pose.x, manifest.nav.eyeHeight, pose.z);
    // "YXZ" turns about the vertical first and then tilts, so looking up or down never rolls the
    // horizon.
    camera.rotation.set(pose.pitch, pose.yaw, 0, "YXZ");
  }

  private viewPose(id: string): Pose {
    const view = this.parts.manifest.views.find((v) => v.id === id);
    if (!view) {
      const known = this.parts.manifest.views.map((v) => v.id).join(", ");
      throw new Error(`walk.to: scene.json has no view "${id}". It has: ${known}`);
    }
    return view.pose;
  }

  dispose(): void {
    this.cameraNode?.interrupt();
    this.listening.abort();
  }

  // ---- Listeners: each one only updates the intent

  private readonly onKeyDown = (event: Event) => {
    const key = event as KeyboardEvent;
    if (!this.enabled || !MOVE_KEYS.has(key.code)) return;
    // macOS sends no keyup for a key released while ⌘ is held, so a ⌘-shortcut would leave the
    // reader walking. Shortcuts are the browser's anyway.
    if (key.metaKey || key.ctrlKey || key.altKey) return;
    const focused = key.target as Partial<Element> | null;
    const isArrow = key.code.startsWith("Arrow");
    if (isArrow && focused?.closest?.(USES_ARROWS)) return;
    if (!isArrow && !focused?.closest?.(TAKES_LETTERS)) return;
    key.preventDefault(); // an arrow key would otherwise scroll whatever can scroll
    this.intent.keys.add(key.code);
  };

  private readonly onKeyUp = (event: Event) => {
    this.intent.keys.delete((event as KeyboardEvent).code);
  };

  // The window lost focus: keys released from now on send their keyup somewhere else.
  private readonly onBlur = () => this.clearInput();

  private clearInput(): void {
    this.intent.keys.clear();
    this.intent.stick = null;
    this.intent.lookX = 0;
    this.intent.lookY = 0;
    this.intent.wheelMetres = 0;
    this.press = null;
  }

  private readonly onPointerDown = (event: PointerEvent) => {
    if (!this.enabled || this.press) return;
    if (event.pointerType === "mouse" && event.button !== 0) return;
    const { canvas, focus } = this.parts;
    // A press on the scene gives it the keyboard focus, which is what turns W A S D on.
    focus.focus({ preventScroll: true });
    // Keeps the drag ours if the pointer leaves the canvas before release.
    canvas.setPointerCapture(event.pointerId);
    this.press = {
      id: event.pointerId,
      touch: event.pointerType === "touch",
      startX: event.clientX,
      startY: event.clientY,
      lastX: event.clientX,
      lastY: event.clientY,
      dragging: false,
    };
  };

  private readonly onPointerMove = (event: PointerEvent) => {
    const { press, intent } = this;
    if (!press || event.pointerId !== press.id) return;
    const dx = event.clientX - press.startX;
    const dy = event.clientY - press.startY;
    if (press.touch) {
      intent.stick = { dx, dy }; // touchAxis() supplies the 12 px dead zone
      return;
    }
    if (!press.dragging && Math.hypot(dx, dy) < CLICK_SLOP_PX) return;
    press.dragging = true;
    intent.lookX += event.clientX - press.lastX;
    intent.lookY += event.clientY - press.lastY;
    press.lastX = event.clientX;
    press.lastY = event.clientY;
  };

  private readonly onPointerUp = (event: PointerEvent) => {
    if (!this.press || event.pointerId !== this.press.id) return;
    this.press = null;
    this.intent.stick = null;
  };

  private readonly onWheel = (event: WheelEvent) => {
    // Browsers also report trackpad pinch as Ctrl-wheel. Leave zoom to the browser.
    if (!this.enabled || event.ctrlKey || event.metaKey) return;
    if (scrollsItself(event.target, this.parts.view)) return; // that pane's wheel, not ours
    event.preventDefault();
    // deltaMode 0 is pixels; Firefox with a mouse wheel reports lines, about 16 px each.
    const px = event.deltaMode === 0 ? event.deltaY : event.deltaY * 16;
    // Wheel up, or two fingers up, walks forward.
    this.intent.wheelMetres -= px * WHEEL_METRES_PER_PX;
  };
}

function samePose(a: Pose, b: Pose): boolean {
  return a.x === b.x && a.z === b.z && a.yaw === b.yaw && a.pitch === b.pitch;
}

/**
 * Whether the wheel event's target, or something around it inside the view, is a pane with its own
 * vertical scrolling: more content than fits, and CSS that lets it scroll.
 */
function scrollsItself(target: EventTarget | null, view: HTMLElement): boolean {
  for (let element = target as HTMLElement | null; element; element = element.parentElement) {
    if (element === view) return false;
    if (element.scrollHeight > element.clientHeight) {
      const { overflowY } = getComputedStyle(element);
      if (overflowY === "auto" || overflowY === "scroll") return true;
    }
  }
  return false;
}
