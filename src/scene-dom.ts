// The virtual DOM that D3 drives (docs/architecture.md §3). Lane B.
//
// This is where a D3 chain turns into pixels: selection.attr("height", 1.2) makes d3 call
// node.setAttribute("height", 1.2), which writes object.scale.y on the node's three.js object.
//
// A working prototype (with an instanced backing this project does not use yet) is in the
// architecture spike: d3spike/vdom.mjs and d3spike/surface.test.mjs (§15).

import type { Object3D } from "three";
import type { SceneNode, SceneSelection } from "./types";

export function createSceneDocument(
  _rootObject: Object3D,
  _models: Map<string, Object3D>,
): { root: SceneNode; scene: SceneSelection } {
  throw new Error("not implemented: createSceneDocument (Lane B)");
}
