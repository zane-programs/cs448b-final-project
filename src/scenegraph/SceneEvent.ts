import type { Vec3 } from "./Manifest";
import type { SceneNode } from "./SceneNode";

/**
 * The event object scene nodes dispatch. ScenePointer.ts creates these for clicks and hovers;
 * selection.dispatch() creates them through SceneDocument.defaultView.CustomEvent.
 */
export class SceneEvent {
  readonly type: "click" | "pointerenter" | "pointerleave" | (string & {});
  /** Whether the event also visits the target's ancestors. `click` does; hovers do not. */
  readonly bubbles: boolean;
  readonly detail: unknown;
  /** World-space hit position, for pointer events. */
  readonly point?: Vec3;
  /** The DOM event that caused this one; d3.pointer(event) reads it. */
  readonly sourceEvent?: Event;
  target: SceneNode | null = null;
  currentTarget: SceneNode | null = null;
  stopped = false;

  constructor(
    type: string,
    init: { bubbles?: boolean; detail?: unknown; point?: Vec3; sourceEvent?: Event } = {},
  ) {
    this.type = type;
    this.bubbles = init.bubbles ?? false;
    this.detail = init.detail;
    this.point = init.point;
    this.sourceEvent = init.sourceEvent;
  }

  stopPropagation(): void {
    this.stopped = true;
  }
}
