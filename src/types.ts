// Every type shared between files. This file is docs/architecture.md §13, verbatim:
// change the spec and this file together, never one without the other.

import type * as d3 from "d3";
import type { Object3D } from "three";
import type { Tables } from "./engine/data-types";

// ---- 13.1 Scene manifest (scene.json)

export type Vec2 = readonly [number, number];
export type Vec3 = readonly [number, number, number];
/** x, y, z, w */
export type Quat = readonly [number, number, number, number];

export interface Pose {
  /** World metres on the floor plane. */
  x: number;
  z: number;
  /** Radians about +Y. 0 looks along -Z; positive turns left. */
  yaw: number;
  /** Radians. Positive looks up. Clamped to ±60°. */
  pitch: number;
}

export interface Transform {
  position: Vec3;
  quaternion: Quat;
  scale: number;
}

export interface SceneManifest {
  version: 1;
  id: string;
  /** If present, asset URLs resolve against this instead of the manifest URL. */
  assetBase?: string;
  /** May be empty. */
  splats: SplatAsset[];
  splatRender: {
    antialiased: boolean;
    maxSh: { desktop: 0 | 1 | 2 | 3; phone: 0 | 1 | 2 | 3 };
  };
  cutouts: Cutout[];
  models: ModelAsset[];
  anchors: Anchor[];
  views: View[];
  nav: NavSpec;
  /** Capture provenance. Not interpreted. */
  capture?: Record<string, unknown>;
}

export interface SplatAsset {
  id: string;
  /** .rad when `paged`; otherwise .spz, .ply or .sog. */
  url: string;
  /** true only for a .rad built by Spark's build-lod. */
  paged: boolean;
  /** Default identity. The real scan omits it: the frame is baked into the file. */
  transform?: Transform;
}

export interface Cutout {
  id: string;
  shape: "box" | "sphere";
  /** Centre, world metres. */
  position: Vec3;
  quaternion: Quat;
  /** Box: full extents along local x, y, z. Sphere: size[0] is the diameter. */
  size: Vec3;
  /** Metres. Default 0.02. */
  softEdge?: number;
  /** Default true. */
  enabled?: boolean;
}

export interface ModelAsset {
  /** Used by `<model src="id">`. */
  id: string;
  url: string;
  /** Load only with ?debug, and show it at the world origin. */
  debug?: boolean;
}

export interface Anchor {
  /** Stable id shared with the data, e.g. "S03-W2". Becomes the scene node's id. */
  id: string;
  /** Open set: "tray_well", "station", "screen", ... Becomes a class on the scene node. */
  type: string;
  station?: string;
  label?: string;
  /** Attach point, world metres. */
  position: Vec3;
  /** Local +Y = surface normal, +Z = toward the diner, +X = the diner's right. */
  quaternion: Quat;
  /** Usable extent along local X (width) and local Z (depth), centred on `position`. */
  surface?: { width: number; depth: number };
  /** Presence inside this radius (metres, on the floor) sets AppState.zone. */
  trigger?: { radius: number };
  /** Not interpreted. */
  meta?: Record<string, unknown>;
}

export interface View {
  id: string;
  label?: string;
  pose: Pose;
}

export interface NavSpec {
  eyeHeight: number;
  /** Player collision radius, metres. */
  radius: number;
  /** Outer boundaries as [x, z] lists. */
  walkable: Vec2[][];
  /** Holes as [x, z] lists. */
  obstacles: Vec2[][];
  spawn: Pose;
  /** collision.glb: pick occlusion and debug picking. Never rendered outside ?debug. */
  proxy?: string;
}

// ---- 13.2 State

export interface MarkRef {
  /** A name the exhibit chooses, so keys from different exhibits cannot collide. */
  layer: string;
  key: string;
}
export interface PlateItem {
  key: string;
  qty: number;
}
export type FilterValue =
  | string
  | number
  | boolean
  | null
  | readonly string[]
  | readonly [number, number];

export interface AppState {
  phase: "loading" | "ready" | "error";
  mode: "free" | "guided";
  /** Anchor id whose trigger contains the player. */
  zone: string | null;
  /** Anchor id the player is looking at. */
  focus: string | null;
  hover: MarkRef | null;
  selection: MarkRef | null;
  plate: readonly PlateItem[];
  /** Replace the object to change a filter; exhibits compare it by identity. */
  filters: Readonly<Record<string, FilterValue>>;
}

export interface State {
  get(): AppState;
  /** Shallow merge. Setting values identical to the current ones is not a change. */
  set(patch: Partial<AppState>): void;
  /** For app.ts only: the change since the last call, or null. */
  takeChange(): { state: AppState; prev: AppState | null } | null;
}

// ---- 13.3 Scene DOM

/**
 * A d3 selection of scene nodes. d3's typings only admit DOM elements, so scene-dom.ts creates this
 * with one cast and exhibits use it as an ordinary selection.
 */
export type SceneSelection = d3.Selection<Element, unknown, null, undefined>;

/** What code outside scene-dom.ts may rely on. The members D3 itself needs are listed in §3.2. */
export interface SceneNode {
  readonly tagName: string;
  /** The three.js object this node owns. Do not touch it on primitives (§3.8). */
  readonly object: Object3D;
  readonly parentNode: SceneNode | null;
  getAttribute(name: string): string | null;
  setAttribute(name: string, value: unknown): void;
  dispatchEvent(event: SceneEvent): boolean;
}

export interface SceneEvent {
  readonly type: "click" | "pointerenter" | "pointerleave" | (string & {});
  target: SceneNode | null;
  currentTarget: SceneNode | null;
  /** World-space hit position, for pointer events. */
  point?: Vec3;
  /** The DOM event that caused this one; d3.pointer(event) reads it. */
  sourceEvent?: Event;
  stopPropagation(): void;
}

// ---- 13.4 Exhibits, overlay, data

export type Slot = "top" | "left" | "right" | "bottom";

export interface Overlay {
  /** The panel element for a slot. Draw into it with D3. */
  panel(slot: Slot): HTMLElement;
  /** Anchor an HTML element to a world position (null hides it). Returns a remove function. */
  label(el: HTMLElement, at: () => Vec3 | null): () => void;
}

export interface Nav {
  /** Current pose. Read it; do not write it. */
  readonly pose: Readonly<Pose>;
  /** Animated move to a view id or a pose. A cut under reduced motion. */
  flyTo(target: string | Pose, ms?: number): void;
}

export interface ExhibitContext {
  /** d3.select(root scene node). Anchors are its child groups: scene.select("#<anchor id>"). */
  scene: SceneSelection;
  manifest: SceneManifest;
  state: State;
  overlay: Overlay;
  nav: Nav;
  data: Data;
  setCutout(id: string, enabled: boolean): void;
}

export interface Exhibit {
  /**
   * Re-run the D3 joins. Called in every frame where state changed, with the previous state.
   * `prev` is null on the first call and after the container resizes: redraw everything.
   */
  update(state: AppState, prev: AppState | null): void;
  /** Optional: runs every frame, for things that follow the camera. */
  frame?(dtSeconds: number): void;
}
/** An exhibit file exports one of these. Build nodes and chart skeletons here; return the hooks. */
export type ExhibitFactory = (ctx: ExhibitContext) => Exhibit | Promise<Exhibit>;

export type Provenance = "observed" | "derived" | "inferred" | "annotated";

/** public/data/catalog.json. Mirrors docs/data-pipeline.md §8.2; change both together. */
export interface Catalog {
  catalog_version: 1;
  snapshot: {
    /** What the site prints to say which data it shows. */
    id: string;
    inputs_sha256: string;
    reference_sha256: string;
    sources: CatalogSource[];
    annotations: CatalogAnnotation[];
    unified: {
      offerings: number;
      services: number;
      dishes: number;
      first_date: string;
      last_date: string;
      defects_applied: Record<string, number>;
    };
  };
  /** One sentence per class, for display. */
  provenance_classes: Record<Provenance, string>;
  tables: Record<string, CatalogTable>;
}

export interface CatalogSource {
  source: string;
  tier: number;
  kind: string;
  priority: number;
  files: number;
  bytes: number;
  first_date: string;
  last_date: string;
  rows_ingested: number;
  rows_in_unified: number;
  /** Credit link text and target. */
  name: string;
  author: string | null;
  url: string | null;
  /** The full credit sentence, for plain-text contexts. */
  attribution: string;
}

export interface CatalogAnnotation {
  variable: string;
  files: { file: string; sha256: string; rows: number }[];
  class: Provenance;
  method_share_of_offerings: Record<string, number>;
  attribution: string;
}

export interface CatalogTable {
  file: string;
  sha256: string;
  bytes: number;
  grain: string;
  scope: string;
  /** rows: [{col: value}, …]. columns: {col: [values…]}. data.table() returns rows either way. */
  shape: "rows" | "columns";
  row_count: number;
  first_date: string | null;
  last_date: string | null;
  columns: CatalogColumn[];
}

export interface CatalogColumn {
  name: string;
  type: "string" | "number" | "boolean" | "string[]";
  nullable: boolean;
  provenance: Provenance;
  description: string;
}

/** Reads public/data/. `T` maps table names to row types; the app uses the generated `Tables`. */
export interface Data<T = Tables> {
  catalog(): Promise<Catalog>;
  /** Fetches once and caches. Always returns row objects, whatever the table's shape on disk. */
  table<K extends keyof T & string>(name: K): Promise<T[K][]>;
}

export interface MountOptions {
  sceneUrl: string;
  exhibits: ExhibitFactory[];
  /** Focus the canvas after "enter". Use when the container fills the viewport. */
  autofocus?: boolean;
  debug?: boolean;
  /** Expose window.__app for smoke tests. */
  test?: boolean;
}
export interface App {
  state: State;
  nav: Nav;
  dispose(): void;
}
