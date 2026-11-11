// The document a tree of scene nodes belongs to: it holds the tag table and creates the nodes
// (agents/web-app-spec.md §3).

import { select } from "d3";
import * as THREE from "three";
import { SceneEvent } from "./SceneEvent";
import { SceneNode, type SceneSelection } from "./SceneNode";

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

// ---- SceneDocument

/**
 * The `ownerDocument` of every scene node. D3 asks it to create nodes and events.
 *
 * `new SceneDocument(rootObject, models)` wraps `rootObject` in a root <group> node, `root`, and
 * `selection` is `d3.select(root)`.
 */
export class SceneDocument {
  /** Loaded scene.json models by id, for <model src="id">. */
  readonly models: Map<string, THREE.Object3D>;
  /** selection.dispatch() builds its event with ownerDocument.defaultView.CustomEvent. */
  readonly defaultView = { CustomEvent: SceneEvent };
  /** The root <group>, which owns the `rootObject` it was given. */
  readonly root: SceneNode;
  readonly selection: SceneSelection;

  constructor(rootObject: THREE.Object3D, models: Map<string, THREE.Object3D>) {
    this.models = models;
    this.root = new SceneNode(this, "group", rootObject);
    // The one cast. d3's typings accept only DOM elements, but at run time d3 uses just the members
    // listed above class SceneNode (SceneNode.ts), so a scene node is a valid thing to select.
    this.selection = select(this.root as unknown as Element);
  }

  /** selection.append("box") and selection.join("box") end up here. */
  createElementNS(_namespace: string, tagName: string): SceneNode {
    const createObject = Object.hasOwn(TAGS, tagName) ? TAGS[tagName] : undefined;
    if (!createObject) throw new Error(`unknown scene tag <${tagName}> (§3.3 lists the tags)`);
    return new SceneNode(this, tagName, createObject());
  }
}
