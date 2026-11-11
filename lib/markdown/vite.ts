// The Vite plugin that lets a scene import a Markdown explainer (agents/d3-scene.md §6):
//
//   // vite.config.ts
//   import { markdown } from "./lib/markdown/vite";
//   export default defineConfig({ plugins: [markdown()] });
//
//   // a scene
//   import intro from "./intro.md";
//   const explainer = intro();
//
// It only connects Vite to compile.ts, which does the work.

import type { Plugin } from "vite";
import { compileMarkdown, FenceError } from "./compile.ts";

export function markdown(): Plugin {
  return {
    name: "d3-scene-markdown",
    transform(source, id) {
      // `?raw` and other queries ask for the file as something else; leave those to Vite.
      if (!id.endsWith(".md")) return null;
      try {
        return { code: compileMarkdown(source), map: null };
      } catch (error) {
        if (error instanceof FenceError) {
          this.error({ message: error.message, id, loc: { line: error.line, column: 0 } });
        }
        throw error;
      }
    },
  };
}
