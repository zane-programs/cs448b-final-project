// Picking and pointer events, in Node: a real three.js camera and raycaster, a stand-in canvas.

import * as THREE from "three";
import { beforeEach, expect, test } from "vitest";
import { SceneDocument } from "../../src/scenegraph/SceneDocument";
import type { SceneEvent } from "../../src/scenegraph/SceneEvent";
import type { SceneNode, SceneSelection } from "../../src/scenegraph/SceneNode";
import { ScenePointer } from "../../src/scenegraph/ScenePointer";

const WIDTH = 400;
const HEIGHT = 200;

/** The few canvas members ScenePointer.ts uses, and a way to fire pointer events at it. */
function standInCanvas() {
  const listeners = new Map<string, (event: PointerEvent) => void>();
  const element = {
    style: { cursor: "" },
    addEventListener: (type: string, listener: (event: PointerEvent) => void) =>
      listeners.set(type, listener),
    removeEventListener: (type: string) => listeners.delete(type),
    getBoundingClientRect: () => ({ left: 10, top: 20, width: WIDTH, height: HEIGHT }),
  };
  return {
    element: element as unknown as HTMLCanvasElement,
    fire(type: string, at: { clientX: number; clientY: number }, buttons = 0) {
      listeners.get(type)?.({ type, button: 0, buttons, ...at } as PointerEvent);
    },
  };
}

// The scene: a camera at the origin looking down -Z at three boxes, 5 m away.
//
//   root ─┬─ #left ──┬─ #a  (x = -2)
//         │          └─ #b  (x =  0)
//         └─ #right ─── #c  (x =  2)
let canvas: ReturnType<typeof standInCanvas>;
let camera: THREE.PerspectiveCamera;
let rootObject: THREE.Group;
let root: SceneNode;
let scene: SceneSelection;
let log: string[];

beforeEach(() => {
  canvas = standInCanvas();
  camera = new THREE.PerspectiveCamera(60, WIDTH / HEIGHT, 0.05, 200);
  rootObject = new THREE.Group();
  ({ root, selection: scene } = new SceneDocument(rootObject, new Map()));
  scene.attr("id", "root");
  const left = scene.append("group").attr("id", "left");
  const right = scene.append("group").attr("id", "right");
  left.append("box").attr("id", "a").attr("position", [-2, -0.5, -5]).datum("datum of a");
  left.append("box").attr("id", "b").attr("position", [0, -0.5, -5]).datum("datum of b");
  right.append("box").attr("id", "c").attr("position", [2, -0.5, -5]).datum("datum of c");
  log = [];
});

/** What renderer.render() does each frame before anything is drawn. */
function renderFrame() {
  camera.updateMatrixWorld();
  rootObject.updateMatrixWorld();
}

/** Client coordinates of the centre of a box, or of empty space. */
function over(target: "a" | "b" | "c" | "nothing") {
  const x = { a: -2, b: 0, c: 2, nothing: 0 }[target];
  const y = target === "nothing" ? 2.5 : 0;
  const ndc = new THREE.Vector3(x, y, -5).project(camera);
  return { clientX: 10 + ((ndc.x + 1) / 2) * WIDTH, clientY: 20 + ((1 - ndc.y) / 2) * HEIGHT };
}

/** Log every event of these types on every node, as "type id". */
function logEvents(...types: string[]) {
  for (const type of types) {
    scene.selectAll("*").on(type, function (event: SceneEvent) {
      log.push(`${event.type} ${(this as unknown as SceneNode).getAttribute("id")}`);
    });
    scene.on(type, (event: SceneEvent) => log.push(`${event.type} root`));
  }
}

function took(): string[] {
  return log.splice(0);
}

/** d3's typings call the event of .on("click", …) a DOM PointerEvent; on scene nodes it is ours. */
const sceneEvent = (event: unknown) => event as SceneEvent;

test("pointerenter and pointerleave fire on exactly the nodes entered and left", () => {
  logEvents("pointerenter", "pointerleave");
  const pointer = new ScenePointer(canvas.element, camera, root, null);
  renderFrame();

  pointer.update();
  expect(took()).toEqual([]); // the pointer has not been seen yet

  canvas.fire("pointermove", over("a"));
  expect(took()).toEqual([]); // events are dispatched once per frame, by update()
  pointer.update();
  expect(took()).toEqual(["pointerenter root", "pointerenter left", "pointerenter a"]);
  expect(canvas.element.style.cursor).toBe("pointer");

  pointer.update();
  expect(took()).toEqual([]); // still over the same node

  canvas.fire("pointermove", over("b"));
  pointer.update();
  expect(took()).toEqual(["pointerleave a", "pointerenter b"]); // the shared ancestors stay entered

  canvas.fire("pointermove", over("c"));
  pointer.update();
  expect(took()).toEqual([
    "pointerleave b",
    "pointerleave left",
    "pointerenter right",
    "pointerenter c",
  ]);

  canvas.fire("pointermove", over("nothing"));
  pointer.update();
  expect(took()).toEqual(["pointerleave c", "pointerleave right", "pointerleave root"]);
  expect(canvas.element.style.cursor).toBe("");
});

test("hover follows marks that move under a still pointer, ignores hidden ones, and pauses during a drag", () => {
  logEvents("pointerenter", "pointerleave");
  const pointer = new ScenePointer(canvas.element, camera, root, null);
  renderFrame();
  canvas.fire("pointermove", over("b"));
  pointer.update();
  took();

  scene.select("#b").attr("visible", false);
  pointer.update();
  expect(took()).toEqual(["pointerleave b", "pointerleave left", "pointerleave root"]);

  scene.select("#c").attr("x", 0); // slides under the pointer
  renderFrame();
  pointer.update();
  expect(took()).toEqual(["pointerenter root", "pointerenter right", "pointerenter c"]);

  canvas.fire("pointermove", over("a"), 1); // button held: looking around
  pointer.update();
  expect(took()).toEqual([]);

  canvas.fire("pointerleave", over("a"));
  pointer.update();
  expect(took()).toEqual(["pointerleave c", "pointerleave right", "pointerleave root"]);
});

test("click fires on the node under the pointer and bubbles to the root", () => {
  logEvents("click");
  const clicks: { datum: unknown; target: unknown; point: unknown; source: unknown }[] = [];
  scene.select("#a").on("click.detail", (event, d) => {
    const { target, point, sourceEvent } = sceneEvent(event);
    clicks.push({ datum: d, target, point, source: sourceEvent });
  });
  const pointer = new ScenePointer(canvas.element, camera, root, null);
  renderFrame();

  canvas.fire("pointerdown", over("a"), 1);
  canvas.fire("pointerup", over("a"));
  expect(took()).toEqual(["click a", "click left", "click root"]);
  expect(clicks).toHaveLength(1);
  expect(clicks[0]?.datum).toBe("datum of a");
  expect(clicks[0]?.target).toBe(root.querySelector("#a"));
  // The ray to the box's centre meets its front face (z = -4.5) nine tenths of the way there.
  expect(clicks[0]?.point).toEqual([expect.closeTo(-1.8), expect.closeTo(0), expect.closeTo(-4.5)]);
  expect(clicks[0]?.source).toMatchObject({ type: "pointerup", ...over("a") });

  scene.select("#left").on("click.stop", (event) => sceneEvent(event).stopPropagation());
  canvas.fire("pointerdown", over("a"), 1);
  canvas.fire("pointerup", over("a"));
  expect(took()).toEqual(["click a", "click left"]);

  const { clientX, clientY } = over("b");
  canvas.fire("pointerdown", { clientX: clientX - 5, clientY }, 1);
  canvas.fire("pointerup", { clientX, clientY });
  expect(took()).toEqual([]); // the pointer travelled 5 px: a drag, not a click

  canvas.fire("pointerdown", over("nothing"), 1);
  canvas.fire("pointerup", over("nothing"));
  expect(took()).toEqual([]);

  pointer.dispose();
  canvas.fire("pointerdown", over("a"), 1);
  canvas.fire("pointerup", over("a"));
  expect(took()).toEqual([]);
});

test("a proxy hit in front suppresses the pick; a proxy behind does not", () => {
  logEvents("pointerenter", "click");
  // A wall across the line of sight to #b, as a counter front in collision.glb would be.
  const wallAt = (z: number) => {
    const proxy = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 4));
    proxy.position.set(0, 0, z);
    proxy.visible = false; // the proxy is never rendered outside ?debug, and still blocks picks
    return proxy;
  };
  const hoverAndClick = (target: "a" | "b") => {
    canvas.fire("pointermove", over(target));
    pointer.update();
    canvas.fire("pointerdown", over(target), 1);
    canvas.fire("pointerup", over(target));
    return took();
  };

  let pointer = new ScenePointer(canvas.element, camera, root, wallAt(-3)); // in front of #b
  renderFrame();
  expect(hoverAndClick("b")).toEqual([]);
  expect(hoverAndClick("a")).toEqual([
    "pointerenter root",
    "pointerenter left",
    "pointerenter a",
    "click a",
    "click left",
    "click root",
  ]);
  pointer.dispose();

  pointer = new ScenePointer(canvas.element, camera, root, wallAt(-7)); // behind #b
  expect(hoverAndClick("b")).toEqual([
    "pointerenter root",
    "pointerenter left",
    "pointerenter b",
    "click b",
    "click left",
    "click root",
  ]);
});
