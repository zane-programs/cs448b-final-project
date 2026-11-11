import { defineConfig } from "@playwright/test";

// Browser tests (agents/web-app-spec.md §11), in two projects:
//
//   smoke     the site as index.html serves it, from the production build: e2e/smoke.spec.ts (the
//             hall page) and e2e/article.spec.ts (the demo article).
//   dev       pages the production build does not contain, so they use the dev server:
//             e2e/harness.spec.ts, the renderer and scene loader alone (e2e/harness/), and
//             e2e/embed.spec.ts, two views on a scrolling page (e2e/embed/).
//
// Each project has its own server on a fixed port. strictPort and reuseExistingServer: false make
// a busy port an error, never a silent test of some other checkout's server.
const SMOKE_PORT = 4310;
const DEV_PORT = 4311;

export default defineConfig({
  testDir: "e2e",
  // One browser at a time: the GPU tests share the machine with whoever is using it.
  workers: 1,
  // Spark draws nothing until a worker has sorted the splats, which can take seconds at background
  // priority. Tests poll for pixels, so these are ceilings, not waits.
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
      testMatch: ["smoke.spec.ts", "article.spec.ts"],
      use: { baseURL: `http://localhost:${SMOKE_PORT}/` },
    },
    {
      name: "dev",
      testMatch: ["harness.spec.ts", "embed.spec.ts"],
      use: { baseURL: `http://localhost:${DEV_PORT}/` },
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
      command: `pnpm dev --port ${DEV_PORT} --strictPort`,
      url: `http://localhost:${DEV_PORT}/`,
      reuseExistingServer: false,
    },
  ],
});
