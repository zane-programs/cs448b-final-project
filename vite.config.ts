import { defineConfig } from "vitest/config";

export default defineConfig({
  // Relative asset paths, so the built site works from any folder on any static host.
  base: "./",
  build: { target: "es2023" },
  test: {
    environment: "node",
    // src/ only while src/state.test.ts is there.
    include: ["tests/**/*.test.ts", "src/**/*.test.ts"],
  },
});
