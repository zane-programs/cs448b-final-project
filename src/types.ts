// Temporary: goes away with app.ts when SceneView lands.
//
// The types app.ts, state.ts and the exhibits still share (docs/architecture.md §13.2, §13.4).
// Every other type now lives in the file of the class it describes.

import type { Data } from "./engine/Data";
import type { Navigation } from "./engine/Navigation";
import type { Overlay } from "./engine/Overlay";
import type { SceneManifest } from "./scenegraph/Manifest";
import type { SceneSelection } from "./scenegraph/SceneNode";

export type { Slot } from "./engine/Overlay";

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

// ---- 13.4 Exhibits

export interface ExhibitContext {
  /** d3.select(root scene node). Anchors are its child groups: scene.select("#<anchor id>"). */
  scene: SceneSelection;
  manifest: SceneManifest;
  state: State;
  overlay: Overlay;
  nav: Navigation;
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
  nav: Navigation;
  dispose(): void;
}
