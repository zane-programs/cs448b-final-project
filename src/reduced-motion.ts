// The one place transition durations are zeroed for prefers-reduced-motion
// (docs/architecture.md §3.6).

import { selection, transition } from "d3";

let isReducedNow: () => boolean = () => false;
let installed = false;

/**
 * While `isReduced()` returns true, every d3 transition (on scene nodes, on SVG, and guided camera
 * moves) gets delay 0 and duration 0: it jumps to its end state on the next tick and still fires
 * its "start" and "end" events, so code that waits for a transition keeps working.
 *
 * Why this patches d3's prototypes: exhibits are ordinary D3 and call .transition().duration(600)
 * themselves. These three methods are the only places a transition's timing is set, so wrapping
 * them covers every transition in the app; the alternative is a check at each call site, and one
 * forgotten check is an animation that ignores the user's setting.
 */
export function installReducedMotion(isReduced: () => boolean): void {
  isReducedNow = isReduced;
  if (installed) return; // mount() can run more than once on a page; wrap only once
  installed = true;

  const { duration, delay } = transition.prototype;
  transition.prototype.duration = function (...args: unknown[]) {
    return args.length > 0 && isReducedNow() ? duration.call(this, 0) : duration.apply(this, args);
  };
  transition.prototype.delay = function (...args: unknown[]) {
    return args.length > 0 && isReducedNow() ? delay.call(this, 0) : delay.apply(this, args);
  };

  // A transition that never calls .duration() would otherwise keep d3's default of 250 ms.
  const startTransition = selection.prototype.transition;
  selection.prototype.transition = function (...args: unknown[]) {
    const started = startTransition.apply(this, args);
    return isReducedNow() ? duration.call(started, 0) : started;
  };
}
