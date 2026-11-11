import type { Vec3 } from "../scenegraph/Manifest";
import type { SceneSelection } from "../scenegraph/SceneNode";
import { BaseElement } from "./BaseElement";

/**
 * An element drawn in the 3D scene, out of scene nodes: <group>, <box>, <cylinder>, <sphere>,
 * <plane>, <mesh>, <model> (docs/architecture.md lists the tags and their attributes).
 *
 * The root is a <group>. Units are metres, in the frame of the parent the element was given. On
 * an anchor from scene.json that frame is: +Y out of the surface, +Z toward the diner, +X to the
 * diner's right, with the origin at the anchor's point.
 */
export abstract class Element3D<
  Data,
  Events extends Record<string, unknown> = Record<never, never>,
> extends BaseElement<Data, Events> {
  constructor(parent: SceneSelection, ...eventNames: (keyof Events & string)[]) {
    super(parent, "group", ...eventNames);
  }

  /** Shift the element from its parent's origin, in metres. */
  moveTo(position: Vec3): this {
    this.root.attr("position", position);
    return this;
  }
}
