// d3-scene: D3, extended to a walkable 3D scene and what is laid over it.
//
//   import * as d3 from "d3";
//   import * as d3s from "d3-scene";
//
// This file is the whole public surface. Anything it does not export is internal. lib/README.md
// describes each name; agents/d3-scene.md is the design.

export type { Choices, Preferences } from "./a11y/Preferences";
export { type Block, type Explainer, explainer } from "./markdown/explainer";
export { mount } from "./mount";
export type { Anchor, Pose, SceneManifest, Vec2, Vec3, View } from "./render/Manifest";
export { type HtmlSelection, Scene, type SceneClass } from "./Scene";
export type { SceneViewOptions } from "./SceneView";
export type { Walk } from "./walk/Walk";
export type { SceneEvent } from "./world/SceneEvent";
export type { SceneSelection } from "./world/SceneNode";
export { type AttributeDefinition, type TagDefinition, tag } from "./world/tags";
