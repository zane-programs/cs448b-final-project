// The one place transition durations are zeroed for prefers-reduced-motion
// (docs/architecture.md §3.6). Lane B.

export function installReducedMotion(_isReduced: () => boolean): void {
  throw new Error("not implemented: installReducedMotion (Lane B)");
}
