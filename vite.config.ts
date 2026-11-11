import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";
import { markdown } from "./lib/markdown/vite.ts";

const lib = fileURLToPath(new URL("./lib", import.meta.url));

export default defineConfig({
  // Relative asset paths, so the built site works from any folder on any static host.
  base: "./",
  build: { target: "es2023" },
  // Lets a scene import a Markdown explainer: import intro from "./intro.md".
  plugins: [markdown()],
  resolve: {
    // The project imports the library by name, as it would an installed package:
    //   import * as d3s from "d3-scene";                          lib/index.ts
    //   import { DemoRoom } from "d3-scene/examples/DemoRoom";    lib/examples/DemoRoom.ts
    // tsconfig.json says the same thing to the type checker.
    alias: [
      { find: /^d3-scene$/, replacement: `${lib}/index.ts` },
      { find: /^d3-scene\//, replacement: `${lib}/` },
    ],
  },
  test: {
    environment: "node",
    include: ["tests/**/*.test.ts"],
  },
});
