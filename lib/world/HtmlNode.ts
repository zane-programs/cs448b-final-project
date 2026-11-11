// <html>: a node of the 3D tree whose content is ordinary HTML and SVG (agents/d3-scene.md §5.4).
//
// Seen from above it is a scene node like a box: it joins, has a position in metres, transitions,
// and moves with its parent. Seen from below it is a real element: a D3 chain that reaches it
// carries on into the browser's own DOM.
//
//   const card = world.select("#warmer-1").append("html").attr("y", 1.35);   // a 3D node
//   card.append("svg").datum(rows).call(chart);                              // real SVG from here
//
// How the crossing works. To make a child, D3 asks the parent node for its ownerDocument and
// namespaceURI and calls createElement on that document; it then calls appendChild, querySelector
// and the rest on the parent node. A scene node answers with the scene's document. This node
// answers with the browser's, and hands every child operation on to its element. Nothing in D3 is
// patched.

import type { Object3D } from "three";
import type { SceneDocument } from "./SceneDocument";
import type { SceneEvent } from "./SceneEvent";
import { SceneNode } from "./SceneNode";
import { definitionOf } from "./tags";

/** The attributes that place the node in the 3D world. Every other one goes to its element. */
const PLACEMENT = new Set([
  "x",
  "y",
  "z",
  "position",
  "rx",
  "ry",
  "rz",
  "rotation",
  "quaternion",
  "scale",
  "matrix",
  "visible",
  "face",
  "id",
]);

type Listener = (this: SceneNode, event: SceneEvent) => void;

export class HtmlNode extends SceneNode {
  /** The real element that holds this node's content: a <div> in the layer over the canvas. */
  readonly element: HTMLElement;
  // d3 removes a listener by handing back the function it added, so remember what each became.
  private readonly bound = new Map<Listener, EventListener>();

  constructor(document: SceneDocument, tagName: string, object: Object3D) {
    super(document, tagName, object);
    const element = definitionOf(tagName).html?.(object);
    if (!element) throw new Error(`<${tagName}> does not say which element holds its HTML`);
    this.element = element;
  }

  // ---- What D3 asks before it creates a child: answered with the browser's document.

  override get ownerDocument(): unknown {
    return this.element.ownerDocument;
  }
  override get namespaceURI(): string {
    return this.element.namespaceURI ?? "http://www.w3.org/1999/xhtml";
  }

  // ---- Children are real elements. The parameter and return types are those of the base class,
  // because that is what the scene side of D3's typings sees; at run time D3 passes and expects
  // the browser's own nodes here, hence the casts, which are confined to this section.

  override appendChild(child: SceneNode): SceneNode {
    this.element.appendChild(child as unknown as Node);
    return child;
  }
  override insertBefore(child: SceneNode, before: SceneNode | null): SceneNode {
    this.element.insertBefore(child as unknown as Node, before as unknown as Node | null);
    return child;
  }
  override removeChild(child: SceneNode): SceneNode {
    this.element.removeChild(child as unknown as Node);
    return child;
  }
  override querySelector(selector: string): SceneNode | null {
    return this.element.querySelector(selector) as unknown as SceneNode | null;
  }
  override querySelectorAll(selector: string): SceneNode[] {
    return Array.from(this.element.querySelectorAll(selector)) as unknown as SceneNode[];
  }
  override get children(): SceneNode[] {
    return Array.from(this.element.children) as unknown as SceneNode[];
  }
  override get firstElementChild(): SceneNode | null {
    return this.element.firstElementChild as unknown as SceneNode | null;
  }

  // ---- .text(), .html() and .style() mean what they mean on any element.

  override get textContent(): string {
    return this.element.textContent ?? "";
  }
  override set textContent(value: unknown) {
    this.element.textContent = String(value ?? "");
  }
  override get innerHTML(): string {
    return this.element.innerHTML;
  }
  override set innerHTML(value: unknown) {
    this.element.innerHTML = String(value ?? "");
  }
  override get style(): CSSStyleDeclaration {
    return this.element.style;
  }

  // ---- Attributes: where the node is belongs to the 3D side; everything else to the element.

  override setAttribute(name: string, value: unknown): void {
    if (name === "class") {
      super.setAttribute(name, value); // so that world.selectAll("html.card") finds it
      // Keep the library's pointer handling even when the author supplies their own classes.
      this.element.className = `d3s-html ${String(value)}`;
    } else if (this.isPlacement(name)) {
      super.setAttribute(name, value);
    } else {
      this.element.setAttribute(name, String(value));
    }
  }
  override getAttribute(name: string): string | null {
    if (name === "class" || this.isPlacement(name)) return super.getAttribute(name);
    return this.element.getAttribute(name);
  }
  override removeAttribute(name: string): void {
    if (name === "class") {
      super.removeAttribute(name);
      this.element.className = "d3s-html";
    } else if (this.isPlacement(name)) {
      super.removeAttribute(name);
    } else {
      this.element.removeAttribute(name);
    }
  }

  private isPlacement(name: string): boolean {
    return PLACEMENT.has(name) || definitionOf(this.tagName).attributes?.[name] !== undefined;
  }

  // ---- Events are the browser's: a click on the card is a real click on a real element.

  override addEventListener(type: string, listener: Listener): void {
    // d3's listener reads `this.__data__`, and the datum is on this node, not on the element.
    const bound: EventListener = (event) => listener.call(this, event as unknown as SceneEvent);
    this.bound.set(listener, bound);
    this.element.addEventListener(type, bound);
  }
  override removeEventListener(type: string, listener: Listener): void {
    const bound = this.bound.get(listener);
    if (bound) this.element.removeEventListener(type, bound);
    this.bound.delete(listener);
  }
  override dispatchEvent(event: SceneEvent): boolean {
    return this.element.dispatchEvent(event as unknown as Event);
  }
}
