// The virtual DOM that D3 drives (agents/web-app-spec.md §3, agents/d3-scene.md §5.2).
//
// This is where a D3 chain turns into pixels: selection.attr("height", 1.2) makes d3 call
// node.setAttribute("height", 1.2), which writes object.scale.y on the node's three.js object.
// One scene node owns one three.js object.
//
// In reading order: selectors, SceneNode, and the helpers that read attribute values. The table
// of tags is tags.ts, with one file per tag in tags/; what fill, opacity and shading do to
// materials is appearance.ts; the document that creates nodes is SceneDocument.ts; the event
// object is SceneEvent.ts.

import type * as d3 from "d3";
import * as THREE from "three";
import {
  materialsOf,
  type Shading,
  setFill,
  setMaterial,
  setOpacity,
  setShading,
  uniformsNamed,
} from "./appearance";
import type { SceneDocument } from "./SceneDocument";
import type { SceneEvent } from "./SceneEvent";
import { definitionOf, type TagDefinition } from "./tags";

/**
 * A d3 selection of scene nodes. d3's typings only admit DOM elements, so SceneDocument creates
 * this with one cast and the rest of the app uses it as an ordinary selection.
 */
export type SceneSelection = d3.Selection<Element, unknown, null, undefined>;

// Attributes a node only stores: the accessibility ones, which lib/a11y/ reads to build each
// mark's twin for keyboards and screen readers (agents/d3-scene.md §9.2), and data-* for your own
// use. They do nothing to the three.js object.
const PLAIN_ATTRIBUTE = /^(aria-[\w-]+|data-[\w-]+|role|tabindex)$/;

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

type Listener = (this: SceneNode, event: SceneEvent) => void;

// ---- SceneNode

/**
 * A scene node: the part of the DOM `Element` interface that D3 uses, on top of one three.js
 * object.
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
 *   must throw      style, innerHTML, cloneNode: what a 3D node cannot do. textContent works on
 *                   the tags that define text. HtmlNode.ts is the one node that can do them all.
 */
export class SceneNode {
  /** The scene document this node belongs to: the camera, the models, the walk. */
  readonly document: SceneDocument;
  readonly tagName: string;
  /** The three.js object this node owns. Do not touch it on primitives (§3.8). */
  readonly object: THREE.Object3D;

  /** What D3 asks to create this node's children: document.createElementNS(namespaceURI, tag). */
  get ownerDocument(): unknown {
    return this.document;
  }
  /** Any constant except the XHTML namespace, so that selection.append calls createElementNS. */
  get namespaceURI(): string {
    return "urn:scene";
  }

  // Why children are a doubly linked list, not an array: selection.join() ends in
  // selection.order(), which asks every node whether the next one follows it and re-inserts the
  // ones that do not. With links, that question and the move are constant time in the usual
  // case; with an array and indexOf, a join of n nodes would cost n².
  parentNode: SceneNode | null = null;
  firstChild: SceneNode | null = null;
  lastChild: SceneNode | null = null;
  nextSibling: SceneNode | null = null;
  previousSibling: SceneNode | null = null;

  private readonly definition: TagDefinition;
  private id: string | null = null;
  protected classes: string[] = [];
  private readonly plain = new Map<string, string>();
  private listeners: { type: string; listener: Listener }[] = [];
  // The one place a node keeps values of its own. A model's file arrives after .attr("fill", …)
  // has run, and new shading means new materials, so these are needed to put the look back.
  private readonly look: { fill?: string; opacity?: number; shading?: Shading } = {};
  private customMaterial: THREE.Material | null = null;

  constructor(document: SceneDocument, tagName: string, object: THREE.Object3D) {
    this.document = document;
    this.tagName = tagName;
    this.definition = definitionOf(tagName);
    this.object = object;
    object.userData.node = this; // how a raycast hit finds its node (ScenePointer.ts)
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
    if (!this.definition.children) {
      throw new Error(`scene <${this.tagName}> cannot have children; a <group> can`);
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
    this.document.revision++;
    return child;
  }

  // The removed node's material is not disposed: d3 may insert the node again, and a basic
  // material holds no GPU memory of its own.
  removeChild(child: SceneNode): SceneNode {
    if (child.parentNode !== this) throw new Error("removeChild: the node is not a child");
    child.unlink();
    this.object.remove(child.object);
    this.document.facing.delete(child);
    this.document.screenSized.delete(child);
    this.document.revision++;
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

  // ---- Attributes (agents/d3-scene.md §5.2, §5.5).
  //
  // A tag's own attributes come first (tags.ts). The rest are the ones every node has. Transforms
  // are read from and written to the three.js object, which is the only copy of them.

  setAttribute(name: string, value: unknown): void {
    const own = this.definition.attributes?.[name];
    if (own) {
      own.set(this.object, value, this);
      return;
    }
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
      case "matrix":
        // The whole local transform, for what the attributes above cannot say (a shear, a mirror).
        // While it is set, three.js stops rebuilding the matrix from position, rotation and scale.
        this.object.matrixAutoUpdate = false;
        this.object.matrix.fromArray(
          value instanceof THREE.Matrix4 ? value.elements : toNumbers(name, value, 16),
        );
        this.object.matrixWorldNeedsUpdate = true;
        return;
      case "visible":
        this.object.visible = value !== false && value !== "false";
        this.document.revision++;
        return;
      case "fill":
        // String(): d3 passes colour objects such as d3.rgb(…) through as they are.
        this.look.fill = String(value);
        setFill(this.styled(name), this.look.fill);
        return;
      case "opacity":
        this.look.opacity = toNumber(name, value);
        setOpacity(this.styled(name), this.look.opacity);
        return;
      case "shading":
        this.look.shading = String(value) as Shading;
        this.styled(name);
        this.restyle(); // the new materials start without this node's fill and opacity
        return;
      case "face":
        if (value !== "camera") throw new Error('scene attribute "face" can only be "camera"');
        this.document.facing.add(this);
        return;
      case "id":
        this.id = String(value);
        return;
      case "class":
        this.classes = String(value).split(/\s+/).filter(Boolean);
        return;
      default:
        if (name.startsWith("u-")) {
          const number = toNumber(name, value);
          for (const uniform of uniformsNamed(this.styled(name), name.slice(2))) {
            uniform.value = number;
          }
        } else if (PLAIN_ATTRIBUTE.test(name)) {
          this.plain.set(name, String(value));
          this.document.revision++;
        } else {
          throw new Error(`unknown scene attribute "${name}" on <${this.tagName}>`);
        }
    }
  }

  // Why this returns strings although the values are numbers: that is the DOM's contract, and
  // d3-transition depends on it. When a transition starts, d3 compares getAttribute(name) with
  // String(target) to skip a tween that would change nothing, and passes the start value to an
  // interpolator that parses it. The interpolated numbers still reach setAttribute as numbers.
  getAttribute(name: string): string | null {
    const own = this.definition.attributes?.[name];
    if (own) return asAttribute(own.get(this.object, this));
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
      case "matrix":
        if (this.object.matrixAutoUpdate) this.object.updateMatrix();
        return this.object.matrix.elements.join(",");
      case "visible":
        return String(this.object.visible);
      case "fill": {
        // "rgb(r,g,b)", which d3 parses as the colour a transition starts from.
        const coloured = materialsOf(this.styled(name)).find((material) => material.color);
        return coloured?.color?.getStyle() ?? this.look.fill ?? null;
      }
      case "opacity":
        return String(materialsOf(this.styled(name))[0]?.opacity ?? this.look.opacity ?? 1);
      case "shading":
        return this.look.shading ?? null;
      case "face":
        return this.document.facing.has(this) ? "camera" : null;
      case "id":
        return this.id;
      case "class":
        return this.classes.length > 0 ? this.classes.join(" ") : null;
      default:
        if (name.startsWith("u-")) {
          return String(uniformsNamed(this.styled(name), name.slice(2))[0]?.value);
        }
        if (PLAIN_ATTRIBUTE.test(name)) return this.plain.get(name) ?? null;
        throw new Error(`unknown scene attribute "${name}" on <${this.tagName}>`);
    }
  }

  /** d3 calls this for .attr(name, null), and when an .attr() accessor returns null or undefined. */
  removeAttribute(name: string): void {
    if (name === "id") this.id = null;
    else if (name === "class") this.classes = [];
    else if (name === "matrix") this.object.matrixAutoUpdate = true;
    else if (name === "face") this.document.facing.delete(this);
    else if (PLAIN_ATTRIBUTE.test(name)) {
      this.plain.delete(name);
      this.document.revision++;
    } else {
      throw new Error(`scene attribute "${name}" cannot be removed; give it a value instead`);
    }
  }

  /** The object whose materials `attribute` changes. A container has none of its own. */
  private styled(attribute: string): THREE.Object3D {
    if (this.definition.children) {
      throw new Error(`scene attribute "${attribute}" is not valid on <${this.tagName}>`);
    }
    return this.object;
  }

  /**
   * Puts this node's material, shading, fill and opacity back onto what it draws. A tag calls it
   * after replacing that: a model does when its file arrives, since .attr("fill", …) usually ran
   * before then.
   */
  restyle(): void {
    if (this.customMaterial) setMaterial(this.object, this.customMaterial);
    else if (this.look.shading) setShading(this.object, this.look.shading);
    if (this.look.fill !== undefined) setFill(this.object, this.look.fill);
    if (this.look.opacity !== undefined) setOpacity(this.object, this.look.opacity);
  }

  // selection.property("geometry", …) on a <mesh>, and selection.property("material", …) on a
  // <mesh>, a <model> or a tag of your own: where custom geometry and shaders go in.
  get geometry(): THREE.BufferGeometry {
    return this.customMesh().geometry;
  }
  set geometry(geometry: THREE.BufferGeometry) {
    this.customMesh().geometry = geometry;
  }
  get material(): THREE.Material | null {
    return this.customMaterial ?? materialsOf(this.styled("material"))[0] ?? null;
  }
  set material(material: THREE.Material) {
    this.customMaterial = material;
    setMaterial(this.styled("material"), material);
  }

  private customMesh(): THREE.Mesh {
    if (!(this.object instanceof THREE.Mesh)) {
      throw new Error(`<${this.tagName}> has no geometry property; a <mesh> does`);
    }
    return this.object;
  }

  // ---- Events. selection.on() registers here; ScenePointer.ts and selection.dispatch() dispatch.

  addEventListener(type: string, listener: Listener): void {
    this.listeners = [...this.listeners, { type, listener }];
    this.document.revision++;
  }

  removeEventListener(type: string, listener: Listener): void {
    this.listeners = this.listeners.filter((l) => l.type !== type || l.listener !== listener);
    this.document.revision++;
  }

  hasListeners(): boolean {
    return this.listeners.length > 0;
  }

  /** Whether anything listens for `type` on this node itself. */
  listensFor(type: string): boolean {
    return this.listeners.some((l) => l.type === type);
  }

  dispatchEvent(event: SceneEvent): boolean {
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

  get style(): CSSStyleDeclaration {
    throw new Error("3D nodes have no CSS: use .attr(), not .style(). An <html> node has both.");
  }
  // selection.text() works on the tags that say what text means for them (<text>).
  get textContent(): string {
    const text = this.definition.text;
    if (!text) throw new Error(`<${this.tagName}> has no text; a <text> node does`);
    return String(text.get(this.object, this) ?? "");
  }
  set textContent(value: unknown) {
    const text = this.definition.text;
    if (!text) throw new Error(`<${this.tagName}> has no text; a <text> node does`);
    text.set(this.object, value ?? "", this);
    this.document.revision++;
  }
  get innerHTML(): string {
    throw new Error("3D nodes do not support .html(); use .append(). An <html> node does.");
  }
  set innerHTML(_value: unknown) {
    throw new Error("3D nodes do not support .html(); use .append(). An <html> node does.");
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

/** What an attribute's getter returned, as getAttribute must give it back. */
function asAttribute(value: unknown): string | null {
  if (value === null || value === undefined) return null;
  return Array.isArray(value) ? value.join(",") : String(value);
}

/** Accepts [x, y, z] or "x,y,z"; the string is what d3 produces while it interpolates a vector. */
function toNumbers(name: string, value: unknown, count: number): number[] {
  const numbers = (Array.isArray(value) ? value : String(value).split(",")).map(Number);
  if (numbers.length !== count || numbers.some(Number.isNaN)) {
    throw new Error(`scene attribute "${name}" expects ${count} numbers, got ${String(value)}`);
  }
  return numbers;
}
