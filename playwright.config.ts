import { defineConfig, devices } from "@playwright/test";

// Browser tests run against the built site in out/ (run `just e2e`, which builds first),
// served the way a static host serves it.
export default defineConfig({
  testDir: "e2e",
  use: { baseURL: "http://localhost:4173" },
  projects: [{ name: "chromium", use: devices["Desktop Chrome"] }],
  webServer: {
    command: "python3 -m http.server 4173 --directory out",
    url: "http://localhost:4173",
    reuseExistingServer: false,
  },
});
