// Input, movement, zone and focus, guided moves (docs/architecture.md §6). Lane C.
//
// How this file reads: the event listeners only record what the reader is asking for, the
// "intent" (keys held, mouse-drag pixels, wheel distance, the finger's offset). update(dt), called
// once per frame by app.ts, turns that intent into a new pose, checks it against the floor plan,
// writes the camera, and announces zone and focus when they change. flyTo() moves the pose with a
// d3 transition instead, and any movement input cancels it.
//
// Input is taken only while the canvas has focus (§4.4), so a page around a mounted instance keeps
// its scrolling and its keys until the reader clicks in.
//
// Clicks on scene nodes are not handled here: ScenePointer.ts listens on the same canvas. Nothing
// here calls preventDefault or stopPropagation on pointer events, so both files see every press.
// A press that travels less than CLICK_SLOP_PX is a click there and does not turn the view here;
// one that travels further turns the view here and is not a click there.

import { select } from "d3";
import type { PerspectiveCamera } from "three";
import type { Pose, SceneManifest, Vec2 } from "../scenegraph/Manifest";
import { Emitter } from "./Emitter";
import {
  clampPitch,
  focusOf,
  moveWithCollision,
  shortestArc,
  touchAxis,
  wrapAngle,
  zoneAt,
} from "./navigation-math";

const WALK_SPEED = 1.6; // m/s, for walking and strafing
const TURN_SPEED = 1.8; // rad/s
const LOOK_PER_PX = 0.003; // radians per CSS pixel of mouse drag
const WHEEL_METRES_PER_PX = 0.004; // one notch of a mouse wheel (about 100 px) walks 0.4 m
// One fast spin of the wheel must not carry the player through a thin obstacle in a single frame,
// because collision only tests where the player lands.
const WHEEL_MAX_STEP = 0.25; // metres per frame
/** A press and release that travel less than this are a click, not a drag (§3.5). */
export const CLICK_SLOP_PX = 5;
const DEFAULT_FLY_MS = 1000;

// Each movement key as [forward, right, turn left]. event.code names the physical key, so W A S D
// stay in the same place on any keyboard layout.
const MOVE_KEYS = new Map<string, readonly [number, number, number]>([
  ["KeyW", [1, 0, 0]],
  ["ArrowUp", [1, 0, 0]],
  ["KeyS", [-1, 0, 0]],
  ["ArrowDown", [-1, 0, 0]],
  ["KeyA", [0, -1, 0]],
  ["KeyD", [0, 1, 0]],
  ["ArrowLeft", [0, 0, 1]],
  ["ArrowRight", [0, 0, -1]],
]);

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

/**
 * Walking and looking around one scene. Announces "zone" (the anchor whose trigger contains the
 * player) and "focus" (the anchor the player is looking at), each when it changes.
 */
export class Navigation extends Emitter<{ zone: string | null; focus: string | null }> {
  private readonly canvas: HTMLCanvasElement;
  private readonly camera: PerspectiveCamera;
  private readonly manifest: SceneManifest;
  private readonly current: Pose;
  private currentZone: string | null = null;
  private currentFocus: string | null = null;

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

  constructor(canvas: HTMLCanvasElement, camera: PerspectiveCamera, manifest: SceneManifest) {
    super("zone", "focus");
    this.canvas = canvas;
    this.camera = camera;
    this.manifest = manifest;
    this.current = { ...manifest.nav.spawn, pitch: clampPitch(manifest.nav.spawn.pitch) };

    const options = { signal: this.listening.signal };
    canvas.addEventListener("focus", this.onFocus, options);
    canvas.addEventListener("blur", this.onBlur, options);
    canvas.addEventListener("keydown", this.onKeyDown, options);
    canvas.addEventListener("keyup", this.onKeyUp, options);
    canvas.addEventListener("pointerdown", this.onPointerDown, options);
    canvas.addEventListener("pointermove", this.onPointerMove, options);
    canvas.addEventListener("pointerup", this.onPointerUp, options);
    canvas.addEventListener("pointercancel", this.onPointerUp, options);
    // passive: false, or the browser ignores preventDefault() on wheel events.
    canvas.addEventListener("wheel", this.onWheel, { ...options, passive: false });
    if (this.hasFocus()) this.onFocus();

    this.writeCamera();
  }

  /** Current pose. Read it; do not write it. */
  get pose(): Readonly<Pose> {
    return this.current;
  }

  /** Anchor id whose trigger contains the player. */
  get zone(): string | null {
    return this.currentZone;
  }

  /** Anchor id the player is looking at. */
  get focus(): string | null {
    return this.currentFocus;
  }

  // ---- Per frame: intent → pose → camera, zone and focus

  update(dt: number): void {
    const { intent, current: pose, manifest } = this;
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
    // Dragging right or up looks right or up; positive yaw is a left turn (§5.1).
    const yawChange = turn * TURN_SPEED * dt - intent.lookX * LOOK_PER_PX;
    const pitchChange = -intent.lookY * LOOK_PER_PX;
    intent.lookX = 0;
    intent.lookY = 0;
    intent.wheelMetres = 0;

    if (walk !== 0 || strafe !== 0 || yawChange !== 0 || pitchChange !== 0) {
      this.stopFlight();
      pose.yaw = wrapAngle(pose.yaw + yawChange);
      pose.pitch = clampPitch(pose.pitch + pitchChange);
      // At yaw 0 forward is -Z and right is +X; both rotate with yaw.
      const sin = Math.sin(pose.yaw);
      const cos = Math.cos(pose.yaw);
      const to: Vec2 = [pose.x - sin * walk + cos * strafe, pose.z - cos * walk - sin * strafe];
      [pose.x, pose.z] = moveWithCollision([pose.x, pose.z], to, manifest.nav);
    }

    this.writeCamera();

    const zone = zoneAt([pose.x, pose.z], manifest.anchors, this.currentZone);
    const focus = focusOf(pose, manifest.nav.eyeHeight, manifest.anchors);
    const zoneChanged = zone !== this.currentZone;
    const focusChanged = focus !== this.currentFocus;
    // Both are current before either is announced, so a listener for one can read the other.
    this.currentZone = zone;
    this.currentFocus = focus;
    if (zoneChanged) this.emit("zone", zone);
    if (focusChanged) this.emit("focus", focus);
  }

  private writeCamera(): void {
    const { camera, current: pose } = this;
    camera.position.set(pose.x, this.manifest.nav.eyeHeight, pose.z);
    // "YXZ" turns about the vertical first and then tilts, so looking up or down never rolls the
    // horizon. With this order three.js's rotation matches §5.1's yaw and pitch exactly.
    camera.rotation.set(pose.pitch, pose.yaw, 0, "YXZ");
  }

  // ---- Guided moves

  /** Animated move to a view id or a pose. A cut under reduced motion. */
  flyTo(target: string | Pose, ms = DEFAULT_FLY_MS): void {
    const to = typeof target === "string" ? this.viewPose(target) : target;
    const pose = this.current;
    const from = { ...pose };
    const turn = shortestArc(from.yaw, to.yaw);
    const toPitch = clampPitch(to.pitch);

    this.stopFlight();
    this.flight()
      .transition("fly")
      .duration(ms)
      .tween("pose", () => (t: number) => {
        pose.x = from.x + (to.x - from.x) * t;
        pose.z = from.z + (to.z - from.z) * t;
        pose.yaw = wrapAngle(from.yaw + turn * t);
        pose.pitch = from.pitch + (toPitch - from.pitch) * t;
        // frame() runs nav.update() before it flushes d3's timers, so this tick's pose would
        // otherwise reach the camera one frame late.
        this.writeCamera();
      });
  }

  /** Stops a guided move where it is. */
  private stopFlight(): void {
    this.flight().interrupt("fly");
  }

  private viewPose(id: string): Pose {
    const view = this.manifest.views.find((v) => v.id === id);
    if (!view) throw new Error(`flyTo: the scene manifest has no view "${id}"`);
    return view.pose;
  }

  // The guided move is a d3 transition on this object itself (§3.6). d3 runs transitions on any
  // object; its typings only admit DOM elements, hence the cast.
  private flight() {
    return select(this as unknown as Element);
  }

  dispose(): void {
    this.flight().interrupt("fly");
    this.listening.abort();
    this.canvas.style.touchAction = "";
  }

  // ---- Listeners: each one only updates the intent

  private hasFocus(): boolean {
    return this.canvas.ownerDocument.activeElement === this.canvas;
  }

  private readonly onFocus = () => {
    // Only while focused, so that before the reader clicks in, a finger on the canvas still
    // scrolls the page.
    this.canvas.style.touchAction = "none";
  };

  private readonly onBlur = () => {
    this.canvas.style.touchAction = "";
    // Keys released after focus has gone elsewhere send their keyup there, not here.
    this.intent.keys.clear();
    this.intent.stick = null;
    this.press = null;
  };

  private readonly onKeyDown = (event: KeyboardEvent) => {
    // The listener is on the canvas, not window, so in a browser a key reaches it only while the
    // canvas has focus, never while a form control or the rest of the page has it. The check
    // makes the rule explicit.
    if (!this.hasFocus()) return;
    if (event.code === "Escape") {
      this.canvas.blur();
      return;
    }
    // macOS sends no keyup for a key released while ⌘ is held, so a ⌘-shortcut would leave the
    // player walking. Shortcuts are the browser's anyway.
    if (!MOVE_KEYS.has(event.code) || event.metaKey || event.ctrlKey || event.altKey) return;
    event.preventDefault(); // arrow keys would otherwise scroll the page
    this.intent.keys.add(event.code);
  };

  private readonly onKeyUp = (event: KeyboardEvent) => {
    this.intent.keys.delete(event.code);
  };

  private readonly onPointerDown = (event: PointerEvent) => {
    if (this.press) return;
    if (event.pointerType === "mouse" && event.button !== 0) return;
    // So that a click or tap always focuses the canvas (§4.4), whatever the browser's default.
    this.canvas.focus({ preventScroll: true });
    // Keeps the drag ours if the pointer leaves the canvas before release.
    this.canvas.setPointerCapture(event.pointerId);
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
    if (!this.hasFocus()) return; // not ours: let the page scroll
    event.preventDefault();
    // deltaMode 0 is pixels; Firefox with a mouse wheel reports lines, about 16 px each.
    const px = event.deltaMode === 0 ? event.deltaY : event.deltaY * 16;
    // Wheel up, or two fingers up, walks forward.
    this.intent.wheelMetres -= px * WHEEL_METRES_PER_PX;
  };
}
