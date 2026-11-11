// The virtual DOM that D3 drives (docs/architecture.md §3).
//
// This is where a D3 chain turns into pixels: selection.attr("height", 1.2) makes d3 call
// node.setAttribute("height", 1.2), which writes object.scale.y on the node's three.js object.
// One scene node owns one three.js object and keeps no copy of its values.
//
// In reading order: the tag table, selectors, the event object, SceneNode, SceneDocument,
// createSceneDocument.

import { select } from "d3";
import * as THREE from "three";
import type { SceneEvent, SceneNode as SceneNodeApi, SceneSelection, Vec3 } from "./types";

// ---- Tags (§3.3). Adding a tag is adding a line to TAGS.

// Every node of a tag shares one unit geometry and gets its own material, so colour and opacity
// are per node. Box and cylinder stand on y = 0, so `height` grows upward from where they sit.
const BOX = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0);
const CYLINDER = new THREE.CylinderGeometry(0.5, 0.5, 1, 24).translate(0, 0.5, 0);
const SPHERE = new THREE.SphereGeometry(0.5, 24, 16);
const PLANE = new THREE.PlaneGeometry(1, 1);

const TAGS: Record<string, () => THREE.Object3D> = {
  group: () => new THREE.Group(), // the only tag that may have children
  box: () => new THREE.Mesh(BOX, new THREE.MeshBasicMaterial()),
  cylinder: () => new THREE.Mesh(CYLINDER, new THREE.MeshBasicMaterial()),
  sphere: () => new THREE.Mesh(SPHERE, new THREE.MeshBasicMaterial()),
  plane: () => new THREE.Mesh(PLANE, new THREE.MeshBasicMaterial({ side: THREE.DoubleSide })),
  // Empty until .property("geometry", …) and .property("material", …) fill it in.
  mesh: () => new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial()),
  model: () => new THREE.Group(), // filled by .attr("src", modelId)
};

/** What the attribute code needs from a mesh's material, whichever material class it is. */
type NodeMaterial = THREE.Material & {
  color?: THREE.Color;
  uniforms?: Record<string, THREE.IUniform>;
};

// A blended node must draw after the splats, which three.js draws at renderOrder 0 (§2.3).
const AFTER_SPLATS = 1;

// ---- Selectors (§3.2): "*", "tag", ".class", "#id", and compounds such as "group#S03.anchor".

interface Selector {
  tag: string | null;
  id: string | null;
  classes: string[];
}
const SELECTOR = /^(\*|[A-Za-z][\w-]*)?((?:[#.][\w-]+)*)$/;
const parsedSelectors = new Map<string, Selector>();

function parseSelector(text: string): Selector {
  let selector = parsedSelectors.get(text);
  if (selector) return selector;
  const match = SELECTOR.exec(text);
  if (!match || text === "") {
    throw new Error(`unsupported scene selector: ${JSON.stringify(text)} (§3.2 lists the forms)`);
  }
  const parts = match[2]?.match(/[#.][\w-]+/g) ?? [];
  selector = {
    tag: match[1] === undefined || match[1] === "*" ? null : match[1],
    id: parts.find((part) => part.startsWith("#"))?.slice(1) ?? null,
    classes: parts.filter((part) => part.startsWith(".")).map((part) => part.slice(1)),
  };
  parsedSelectors.set(text, selector);
  return selector;
}

// ---- Events

/**
 * The event object scene nodes dispatch. scene-events.ts creates these for clicks and hovers;
 * selection.dispatch() creates them through SceneDocument.defaultView.CustomEvent.
 */
export class SceneNodeEvent implements SceneEvent {
  readonly type: string;
  /** Whether the event also visits the target's ancestors. `click` does; hovers do not. */
  readonly bubbles: boolean;
  readonly detail: unknown;
  readonly point?: Vec3;
  readonly sourceEvent?: Event;
  target: SceneNode | null = null;
  currentTarget: SceneNode | null = null;
  stopped = false;

  constructor(
    type: string,
    init: { bubbles?: boolean; detail?: unknown; point?: Vec3; sourceEvent?: Event } = {},
  ) {
    this.type = type;
    this.bubbles = init.bubbles ?? false;
    this.detail = init.detail;
    this.point = init.point;
    this.sourceEvent = init.sourceEvent;
  }

  stopPropagation(): void {
    this.stopped = true;
  }
}

type Listener = (this: SceneNode, event: SceneEvent) => void;

// ---- SceneNode

/**
 * A scene node: the part of the DOM `Element` interface that D3 uses, on top of one three.js
 * object. (`SceneNode` in types.ts is the smaller view the rest of the app may rely on.)
 *
 * The member list is not a guess. It was read from the source of d3-selection 3.0.1 and
 * d3-transition 3.0.2, and confirmed by running both against nodes in a recording Proxy:
 *
 *   read by D3      ownerDocument, namespaceURI, parentNode, firstChild, nextSibling,
 *                   previousSibling, children, firstElementChild
 *   must be absent  classList (D3 then edits the `class` attribute instead)
 *   created by D3   __data__, __on, __transition. Deliberately not declared here: D3 tests
 *                   `"__data__" in node`, and a declared field would always be "in".
 *   called by D3    appendChild, insertBefore, removeChild, querySelector, querySelectorAll,
 *                   matches, getAttribute, setAttribute, removeAttribute, addEventListener,
 *                   removeEventListener, dispatchEvent, compareDocumentPosition
 *   must throw      style, textContent, innerHTML, cloneNode: what a scene node cannot do
 */
export class SceneNode implements SceneNodeApi {
  readonly ownerDocument: SceneDocument;
  readonly tagName: string;
  readonly object: THREE.Object3D;
  /** Any constant except the XHTML namespace, so that selection.append calls createElementNS. */
  readonly namespaceURI = "urn:scene";

  // Why children are a doubly linked list, not an array: selection.join() ends in
  // selection.order(), which asks every node whether the next one follows it and re-inserts the
  // ones that do not. With links, that question and the move are constant time in the usual
  // case; with an array and indexOf, a join of n nodes would cost n².
  parentNode: SceneNode | null = null;
  firstChild: SceneNode | null = null;
  lastChild: SceneNode | null = null;
  nextSibling: SceneNode | null = null;
  previousSibling: SceneNode | null = null;

  private id: string | null = null;
  private classes: string[] = [];
  private src: string | null = null;
  private listeners: { type: string; listener: Listener }[] = [];

  constructor(ownerDocument: SceneDocument, tagName: string, object: THREE.Object3D) {
    this.ownerDocument = ownerDocument;
    this.tagName = tagName;
    this.object = object;
    object.userData.node = this; // how a raycast hit finds its node (scene-events.ts)
  }

  // ---- Tree

  get children(): SceneNode[] {
    const children: SceneNode[] = [];
    for (let node = this.firstChild; node; node = node.nextSibling) children.push(node);
    return children;
  }

  get firstElementChild(): SceneNode | null {
    return this.firstChild;
  }

  appendChild(child: SceneNode): SceneNode {
    return this.insertBefore(child, null);
  }

  insertBefore(child: SceneNode, before: SceneNode | null): SceneNode {
    if (this.tagName !== "group") {
      throw new Error(`scene <${this.tagName}> cannot have children; only <group> can`);
    }
    if (before && before.parentNode !== this) {
      throw new Error("insertBefore: the reference node is not a child of this node");
    }
    for (let node: SceneNode | null = this; node; node = node.parentNode) {
      if (node === child) throw new Error("insertBefore: a node cannot be put inside itself");
    }
    if (child === before) return child;

    child.unlink();
    const previous = before ? before.previousSibling : this.lastChild;
    child.parentNode = this;
    child.previousSibling = previous;
    child.nextSibling = before;
    if (previous) previous.nextSibling = child;
    else this.firstChild = child;
    if (before) before.previousSibling = child;
    else this.lastChild = child;

    if (child.object.parent !== this.object) this.object.add(child.object);
    return child;
  }

  // The removed node's material is not disposed: d3 may insert the node again, and a basic
  // material holds no GPU memory of its own.
  removeChild(child: SceneNode): SceneNode {
    if (child.parentNode !== this) throw new Error("removeChild: the node is not a child");
    child.unlink();
    this.object.remove(child.object);
    return child;
  }

  /** Takes this node out of its parent's list. Does not touch the three.js objects. */
  private unlink(): void {
    const parent = this.parentNode;
    if (!parent) return;
    if (this.previousSibling) this.previousSibling.nextSibling = this.nextSibling;
    else parent.firstChild = this.nextSibling;
    if (this.nextSibling) this.nextSibling.previousSibling = this.previousSibling;
    else parent.lastChild = this.previousSibling;
    this.parentNode = null;
    this.previousSibling = null;
    this.nextSibling = null;
  }

  /**
   * D3 calls this only from selection.order() (so also from join and sort), and re-inserts the
   * node unless the answer is exactly 4. So: 4 (DOCUMENT_POSITION_FOLLOWING) if `other` comes
   * later in document order, otherwise 2 (PRECEDING).
   */
  compareDocumentPosition(other: SceneNode): number {
    if (this.nextSibling === other) return 4; // already in order: the usual case

    // Otherwise find where the two paths from the root part ways, and compare those siblings.
    const mine = this.pathFromRoot();
    const theirs = other.pathFromRoot();
    let fork = 0;
    while (fork < mine.length && mine[fork] === theirs[fork]) fork++;
    const myBranch = mine[fork];
    const theirBranch = theirs[fork];
    if (!myBranch) return 4; // `other` is inside this node
    if (!theirBranch) return 2; // `other` contains this node
    for (let node = myBranch.nextSibling; node; node = node.nextSibling) {
      if (node === theirBranch) return 4;
    }
    return 2;
  }

  private pathFromRoot(): SceneNode[] {
    const path: SceneNode[] = [];
    for (let node: SceneNode | null = this; node; node = node.parentNode) path.unshift(node);
    return path;
  }

  // ---- Selectors

  matches(selector: string): boolean {
    const { tag, id, classes } = parseSelector(selector);
    return (
      (tag === null || tag === this.tagName) &&
      (id === null || id === this.id) &&
      classes.every((name) => this.classes.includes(name))
    );
  }

  querySelector(selector: string): SceneNode | null {
    parseSelector(selector); // an unsupported selector throws even when there is nothing to search
    for (let child = this.firstChild; child; child = child.nextSibling) {
      const found = child.matches(selector) ? child : child.querySelector(selector);
      if (found) return found;
    }
    return null;
  }

  querySelectorAll(selector: string, found: SceneNode[] = []): SceneNode[] {
    parseSelector(selector);
    for (let child = this.firstChild; child; child = child.nextSibling) {
      if (child.matches(selector)) found.push(child);
      child.querySelectorAll(selector, found);
    }
    return found;
  }

  // ---- Attributes (§3.4). Each one is read from and written to the three.js object.

  setAttribute(name: string, value: unknown): void {
    const { position, scale, rotation } = this.object;
    switch (name) {
      case "x":
      case "y":
      case "z":
        position[name] = toNumber(name, value);
        return;
      case "width":
        scale.x = toNumber(name, value);
        return;
      case "height":
        scale.y = toNumber(name, value);
        return;
      case "depth":
        scale.z = toNumber(name, value);
        return;
      case "scale":
        scale.setScalar(toNumber(name, value));
        return;
      case "rx":
        rotation.x = toNumber(name, value);
        return;
      case "ry":
        rotation.y = toNumber(name, value);
        return;
      case "rz":
        rotation.z = toNumber(name, value);
        return;
      case "position":
        position.fromArray(toNumbers(name, value, 3));
        return;
      case "size":
        scale.fromArray(toNumbers(name, value, 3));
        return;
      case "rotation":
        rotation.fromArray(toNumbers(name, value, 3) as [number, number, number]);
        return;
      case "quaternion":
        this.object.quaternion.fromArray(toNumbers(name, value, 4));
        return;
      case "visible":
        this.object.visible = value !== false && value !== "false";
        return;
      case "color":
        // String(): d3 passes colour objects such as d3.rgb(…) through as they are.
        this.colorOf().setStyle(String(value));
        return;
      case "opacity": {
        // Splat compositing (§2.3). Splats are drawn in the transparent pass and never write
        // depth. An opaque mesh therefore sorts correctly against the scan. A see-through one
        // must be blended on top of the splats, without writing depth, and then shows through
        // scanned surfaces in front of it. A material with alphaHash stays in the opaque pass
        // (dithered but correctly occluded), so it is left alone.
        const material = this.materialFor(name);
        material.opacity = toNumber(name, value);
        const blended = material.opacity < 1 && !material.alphaHash;
        if (material.transparent !== blended) {
          material.transparent = blended;
          material.depthWrite = !blended;
          material.needsUpdate = true; // three.js compiles "opaque" into the shader
          this.object.renderOrder = blended ? AFTER_SPLATS : 0;
        }
        return;
      }
      case "id":
        this.id = String(value);
        return;
      case "class":
        this.classes = String(value).split(/\s+/).filter(Boolean);
        return;
      case "src": {
        if (this.tagName !== "model") throw this.invalid(name);
        const model = this.ownerDocument.models.get(String(value));
        if (!model) throw new Error(`unknown scene model "${value}"; scene.json lists the ids`);
        this.object.clear().add(model.clone());
        this.src = String(value);
        return;
      }
      default:
        this.uniformFor(name).value = toNumber(name, value);
    }
  }

  // Why this returns strings although the values are numbers: that is the DOM's contract, and
  // d3-transition depends on it. When a transition starts, d3 compares getAttribute(name) with
  // String(target) to skip a tween that would change nothing, and passes the start value to an
  // interpolator that parses it. The interpolated numbers still reach setAttribute as numbers.
  getAttribute(name: string): string | null {
    const { position, scale, rotation } = this.object;
    switch (name) {
      case "x":
      case "y":
      case "z":
        return String(position[name]);
      case "width":
      case "scale":
        return String(scale.x);
      case "height":
        return String(scale.y);
      case "depth":
        return String(scale.z);
      case "rx":
        return String(rotation.x);
      case "ry":
        return String(rotation.y);
      case "rz":
        return String(rotation.z);
      case "position":
        return position.toArray().join(",");
      case "size":
        return scale.toArray().join(",");
      case "rotation":
        return `${rotation.x},${rotation.y},${rotation.z}`;
      case "quaternion":
        return this.object.quaternion.toArray().join(",");
      case "visible":
        return String(this.object.visible);
      case "color":
        return this.colorOf().getStyle(); // "rgb(r,g,b)", which d3 parses as a start colour
      case "opacity":
        return String(this.materialFor(name).opacity);
      case "id":
        return this.id;
      case "class":
        return this.classes.length > 0 ? this.classes.join(" ") : null;
      case "src":
        return this.src;
      default:
        return String(this.uniformFor(name).value);
    }
  }

  /** d3 calls this for .attr(name, null), and when an .attr() accessor returns null or undefined. */
  removeAttribute(name: string): void {
    if (name === "id") this.id = null;
    else if (name === "class") this.classes = [];
    else throw new Error(`scene attribute "${name}" cannot be removed; it was given no value`);
  }

  /** The material behind `color`, `opacity` and `u-*`. Only primitives and <mesh> have one. */
  private materialFor(attribute: string): NodeMaterial {
    if (!(this.object instanceof THREE.Mesh)) throw this.invalid(attribute);
    return this.object.material;
  }

  private colorOf(): THREE.Color {
    const { color } = this.materialFor("color");
    if (!color) throw new Error('scene attribute "color": this material has no colour');
    return color;
  }

  /** `u-<name>` is material.uniforms[name] of a <mesh> with a shader material. */
  private uniformFor(attribute: string): THREE.IUniform {
    if (!attribute.startsWith("u-")) throw new Error(`unknown scene attribute "${attribute}"`);
    const uniform = this.materialFor(attribute).uniforms?.[attribute.slice(2)];
    if (!uniform) throw new Error(`scene attribute "${attribute}": no such uniform`);
    return uniform;
  }

  private invalid(attribute: string): Error {
    return new Error(`scene attribute "${attribute}" is not valid on <${this.tagName}>`);
  }

  // selection.property("geometry" | "material", value) on a <mesh>: where custom shaders go in.
  get geometry(): THREE.BufferGeometry {
    return this.customMesh().geometry;
  }
  set geometry(geometry: THREE.BufferGeometry) {
    this.customMesh().geometry = geometry;
  }
  get material(): THREE.Material | THREE.Material[] {
    return this.customMesh().material;
  }
  set material(material: THREE.Material | THREE.Material[]) {
    this.customMesh().material = material;
  }

  private customMesh(): THREE.Mesh {
    if (this.tagName !== "mesh") {
      throw new Error(`only <mesh> has a geometry and material property, not <${this.tagName}>`);
    }
    return this.object as THREE.Mesh;
  }

  // ---- Events. selection.on() registers here; scene-events.ts and selection.dispatch() dispatch.

  addEventListener(type: string, listener: Listener): void {
    this.listeners = [...this.listeners, { type, listener }];
  }

  removeEventListener(type: string, listener: Listener): void {
    this.listeners = this.listeners.filter((l) => l.type !== type || l.listener !== listener);
  }

  hasListeners(): boolean {
    return this.listeners.length > 0;
  }

  dispatchEvent(event: SceneEvent & { bubbles?: boolean; stopped?: boolean }): boolean {
    event.target ??= this;
    for (let node: SceneNode | null = this; node; node = event.bubbles ? node.parentNode : null) {
      event.currentTarget = node;
      for (const { type, listener } of node.listeners) {
        if (type === event.type) listener.call(node, event);
      }
      if (event.stopped) break;
    }
    event.currentTarget = null;
    return true;
  }

  // ---- What a scene node cannot do. D3 reaches these through .style(), .text(), .html(), .clone().

  get style(): never {
    throw new Error("scene nodes do not support .style() or .styleTween(); use .attr() (§3.4)");
  }
  get textContent(): never {
    throw new Error("scene nodes do not support .text() or .textTween(); use an overlay label");
  }
  set textContent(_value: unknown) {
    throw new Error("scene nodes do not support .text() or .textTween(); use an overlay label");
  }
  get innerHTML(): never {
    throw new Error("scene nodes do not support .html(); use .append()");
  }
  set innerHTML(_value: unknown) {
    throw new Error("scene nodes do not support .html(); use .append()");
  }
  cloneNode(): never {
    throw new Error("scene nodes do not support .clone(); append a new node instead");
  }
}

function toNumber(name: string, value: unknown): number {
  const number = Number(value);
  if (Number.isNaN(number)) {
    throw new Error(`scene attribute "${name}" expects a number, got ${String(value)}`);
  }
  return number;
}

/** Accepts [x, y, z] or "x,y,z"; the string is what d3 produces while it interpolates a vector. */
function toNumbers(name: string, value: unknown, count: number): number[] {
  const numbers = (Array.isArray(value) ? value : String(value).split(",")).map(Number);
  if (numbers.length !== count || numbers.some(Number.isNaN)) {
    throw new Error(`scene attribute "${name}" expects ${count} numbers, got ${String(value)}`);
  }
  return numbers;
}

// ---- SceneDocument

/** The `ownerDocument` of every scene node. D3 asks it to create nodes and events. */
export class SceneDocument {
  /** Loaded scene.json models by id, for <model src="id">. */
  readonly models: Map<string, THREE.Object3D>;
  /** selection.dispatch() builds its event with ownerDocument.defaultView.CustomEvent. */
  readonly defaultView = { CustomEvent: SceneNodeEvent };

  constructor(models: Map<string, THREE.Object3D>) {
    this.models = models;
  }

  /** selection.append("box") and selection.join("box") end up here. */
  createElementNS(_namespace: string, tagName: string): SceneNode {
    const createObject = Object.hasOwn(TAGS, tagName) ? TAGS[tagName] : undefined;
    if (!createObject) throw new Error(`unknown scene tag <${tagName}> (§3.3 lists the tags)`);
    return new SceneNode(this, tagName, createObject());
  }
}

/** Wraps `rootObject` in a root <group> node and returns it with `d3.select(root)`. */
export function createSceneDocument(
  rootObject: THREE.Object3D,
  models: Map<string, THREE.Object3D>,
): { root: SceneNode; scene: SceneSelection } {
  const root = new SceneNode(new SceneDocument(models), "group", rootObject);
  // The one cast. d3's typings accept only DOM elements, but at run time d3 uses just the members
  // listed above SceneNode, so a scene node is a valid thing to select.
  const scene: SceneSelection = select(root as unknown as Element);
  return { root, scene };
}
