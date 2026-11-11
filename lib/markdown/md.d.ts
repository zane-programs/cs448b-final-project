// What `import intro from "./intro.md"` is, for the type checker. The Vite plugin (vite.ts) makes
// the real module from the file; this says what it exports.

declare module "*.md" {
  import type { Explainer } from "d3-scene";

  /** Makes a new explainer from this file, as d3.axisBottom() makes a new axis. */
  const makeExplainer: () => Explainer;
  export default makeExplainer;
}
