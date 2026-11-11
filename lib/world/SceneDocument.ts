// The document a tree of scene nodes belongs to. D3 asks it to create nodes and events; the nodes
// ask it for what they share: the camera, the loaded models, who is following the camera.

import "./tags/index";
import { select } from "d3";
import { type Object3D, PerspectiveCamera, Quaternion, Vector3 } from "three";
import type { Pose } from "../render/Manifest";
import { HtmlNode } from "./HtmlNode";
import { ModelCache } from "./ModelCache";
import { SceneEvent } from "./SceneEvent";
import { SceneNode, type SceneSelection } from "./SceneNode";
import { definitionOf } from "./tags";
import { METRES_PER_PIXEL } from "./tags/html";

/** What the <camera> node needs from the walk behaviour (lib/walk/Walk.ts). */
export interface PoseStore {
  pose(): Readonly<Pose>;
  setPose(change: Partial<Pose>): void;
}

const noModels = new ModelCache(() =>
  Promise.reject(new Error("this scene document was given no way to load models")),
);
const parentTurn = new Quaternion();
const parentScale = new Vector3();
const place = new Vector3();

/**
 * The `ownerDocument` of every scene node.
 *
 * `new SceneDocument(rootObject)` wraps `rootObject` in a root <group> node, `root`, and
 * `selection` is `d3.select(root)`.
 */
export class SceneDocument {
  /** selection.dispatch() builds its event with ownerDocument.defaultView.CustomEvent. */
  readonly defaultView = { CustomEvent: SceneEvent };
  /** The root <group>, which owns the `rootObject` it was given. */
  readonly root: SceneNode;
  readonly selection: SceneSelection;
  /** The three.js camera the <camera> node stands for. */
  readonly camera: PerspectiveCamera;
  /** Where <model href="…"> gets its files. */
  readonly models: ModelCache;
  /** Who moves the <camera>; null until a walk behaviour is connected. */
  walk: PoseStore | null = null;
  /** The nodes with face="camera", turned toward the reader every frame by update(). */
  readonly facing = new Set<SceneNode>();
  /** The <html> nodes with size="screen", rescaled every frame by update(). */
  readonly screenSized = new Set<SceneNode>();
  /** The height of the view in CSS pixels, which size="screen" needs. Set when the view resizes. */
  viewHeight = 600;
  /**
   * Goes up whenever something changes that the accessibility layer shows: the tree, a label, a
   * listener, visibility. lib/a11y/ compares it with the number it last saw.
   */
  revision = 0;

  constructor(
    rootObject: Object3D,
    parts: { camera?: PerspectiveCamera; models?: ModelCache } = {},
  ) {
    this.camera = parts.camera ?? new PerspectiveCamera();
    this.models = parts.models ?? noModels;
    this.root = new SceneNode(this, "group", rootObject);
    // The one cast. d3's typings accept only DOM elements, but at run time d3 uses just the members
    // listed above class SceneNode (SceneNode.ts), so a scene node is a valid thing to select.
    this.selection = select(this.root as unknown as Element);
  }

  /** selection.append("box") and selection.join("box") end up here. */
  createElementNS(_namespace: string, tagName: string): SceneNode {
    const definition = definitionOf(tagName);
    const object = definition.create(this);
    return definition.html
      ? new HtmlNode(this, tagName, object)
      : new SceneNode(this, tagName, object);
  }

  /** Once per frame: turn every face="camera" node toward the reader; resize size="screen". */
  update(): void {
    // How many CSS pixels a metre covers on screen, one metre from the eye.
    const fov = (this.camera.fov * Math.PI) / 180;
    const pixelsPerMetre = this.viewHeight / (2 * Math.tan(fov / 2));
    this.camera.updateWorldMatrix(true, false);
    for (const node of this.screenSized) {
      // Perspective divides by depth along the camera's axis, not distance from the eye.
      // Undo inherited scale as well, so a card's CSS pixels stay pixels under a scaled anchor.
      node.object.getWorldPosition(place).applyMatrix4(this.camera.matrixWorldInverse);
      const scale = Math.abs(place.z) / pixelsPerMetre / METRES_PER_PIXEL;
      parentScale.set(1, 1, 1);
      node.object.parent?.getWorldScale(parentScale);
      node.object.scale.set(
        parentScale.x === 0 ? 0 : scale / parentScale.x,
        parentScale.y === 0 ? 0 : scale / parentScale.y,
        parentScale.z === 0 ? 0 : scale / parentScale.z,
      );
    }

    for (const node of this.facing) {
      // The node's turn is relative to its parent's, so undo the parent's before copying the
      // camera's: the node then ends up with exactly the camera's turn in the world.
      const parent = node.object.parent;
      node.object.quaternion.copy(this.camera.quaternion);
      if (parent) {
        parent.getWorldQuaternion(parentTurn);
        node.object.quaternion.premultiply(parentTurn.invert());
      }
    }
  }
}
