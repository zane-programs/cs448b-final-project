import { defineConfig } from "@playwright/test";

// Browser tests (docs/architecture.md §11), in two projects:
//
//   smoke     e2e/smoke.spec.ts: the whole app, mounted by index.html, from the production build.
//   harness   e2e/harness.spec.ts: the renderer and scene loader alone, on the dev-only page
//             e2e/harness/, which the production build does not contain, so it uses the dev server.
//
// Each project has its own server on a fixed port. strictPort and reuseExistingServer: false make
// a busy port an error, never a silent test of some other checkout's server.
const SMOKE_PORT = 4310;
const HARNESS_PORT = 4311;

export default defineConfig({
  testDir: "e2e",
  // One browser at a time: the GPU tests share the machine with whoever is using it.
  workers: 1,
  // Spark builds its levels of detail in a worker before it draws anything, which takes seconds
  // at background priority. Tests poll for pixels, so these are ceilings, not waits.
  timeout: 90_000,
  expect: { timeout: 30_000 },
  use: {
    // The full Chromium build, not Playwright's default "headless shell". The shell renders WebGL
    // in software (SwiftShader), where a splat scene never finishes drawing; full Chromium uses
    // the real GPU even when headless. Install it with `pnpm exec playwright install chromium`.
    // On a machine with no GPU at all (most CI runners) it also falls back to SwiftShader.
    channel: "chromium",
  },
  projects: [
    {
      name: "smoke",
      testMatch: "smoke.spec.ts",
      use: { baseURL: `http://localhost:${SMOKE_PORT}/` },
    },
    {
      name: "harness",
      testMatch: "harness.spec.ts",
      use: { baseURL: `http://localhost:${HARNESS_PORT}/` },
    },
  ],
  webServer: [
    {
      command: `pnpm build && pnpm preview --port ${SMOKE_PORT} --strictPort`,
      url: `http://localhost:${SMOKE_PORT}/`,
      reuseExistingServer: false,
      timeout: 180_000,
    },
    {
      command: `pnpm dev --port ${HARNESS_PORT} --strictPort`,
      url: `http://localhost:${HARNESS_PORT}/`,
      reuseExistingServer: false,
    },
  ],
});
