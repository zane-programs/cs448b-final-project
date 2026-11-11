// The table of 3D tags (agents/d3-scene.md §5.2). selection.append("box") looks "box" up here.
//
// Every built-in tag is registered with the same tag() call a project uses for its own, in the
// files of tags/, so each of those files is a worked example.

import type { Object3D } from "three";
import type { SceneDocument } from "./SceneDocument";
import type { SceneNode } from "./SceneNode";

/** How one attribute of a tag is read and written. */
export interface AttributeDefinition<O extends Object3D = Object3D> {
  /** The current value. A number, a string, or an array of numbers (read back as "a,b,c"). */
  get(object: O, node: SceneNode): unknown;
  /** `value` is whatever was passed to .attr(): convert it with Number() or String(). */
  set(object: O, value: unknown, node: SceneNode): void;
}

/** What a tag is: the three.js object each node of it owns, and what its own attributes do. */
export interface TagDefinition<O extends Object3D = Object3D> {
  /** Makes the three.js object for a new node. Called once per node. */
  create(document: SceneDocument): O;
  /** Whether nodes of this tag may contain other nodes. Only <group> does, unless you say so. */
  children?: boolean;
  /**
   * Attributes beyond the ones every node has (position, rotation, scale, matrix, visible, fill,
   * opacity, shading, face, id, class, and the accessibility attributes). An entry with the name
   * of a common attribute takes its place for this tag.
   */
  attributes?: Record<string, AttributeDefinition<O>>;
  /** What selection.text() reads and writes. Without it, .text() on the tag is an error. */
  text?: AttributeDefinition<O>;
  /**
   * For a tag whose content is ordinary HTML: the element that holds it. Nodes of such a tag hand
   * their children to that element (HtmlNode.ts). Only the built-in <html> tag uses this.
   */
  html?(object: O): HTMLElement;
}

const definitions = new Map<string, TagDefinition>();

/**
 * Adds a kind of 3D mark. Afterwards it joins like any other:
 *
 *   tag("tray", {
 *     create: () => new THREE.Mesh(trayGeometry, new THREE.MeshBasicMaterial()),
 *     attributes: {
 *       tilt: {
 *         get: (mesh) => mesh.rotation.x,
 *         set: (mesh, value) => { mesh.rotation.x = Number(value); },
 *       },
 *     },
 *   });
 *
 *   world.selectAll("tray").data(rows).join("tray").transition().attr("tilt", (d) => d.angle);
 *
 * Call it once, when the module that defines the tag is loaded, before any node of it is made.
 */
export function tag<O extends Object3D>(name: string, definition: TagDefinition<O>): void {
  if (!/^[a-z][\w-]*$/.test(name)) {
    throw new Error(
      `tag name "${name}" must start with a lower-case letter (letters, digits, - _)`,
    );
  }
  if (definitions.has(name)) throw new Error(`the 3D tag <${name}> is already defined`);
  // The table holds definitions of every object type; each is only ever handed its own.
  definitions.set(name, definition as unknown as TagDefinition);
}

/** The definition of a tag; an error naming the known tags if there is none. */
export function definitionOf(name: string): TagDefinition {
  const definition = definitions.get(name);
  if (!definition) {
    const known = [...definitions.keys()].join(", ");
    throw new Error(`unknown 3D tag <${name}>. Defined tags: ${known}`);
  }
  return definition;
}
