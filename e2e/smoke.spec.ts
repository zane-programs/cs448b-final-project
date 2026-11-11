// Browser smoke tests of the whole app (docs/architecture.md §11): index.html from the production
// build, mounted with ?test so that window.__app exists. The test scene and the placeholder
// exhibit (src/exhibits/placeholder.ts) supply known things to look at: five bars on the anchor
// "warmer-1", a blue back wall, and a "line" trigger 2.5 m around the counter.
//
// The page's clock is Playwright's fake one, installed before the page loads, because d3-timer
// captures the clock when it loads (§3.6). It runs at real speed until a test pauses it.
// Every pixel check polls: Spark draws nothing until a worker has sorted the splats.

import { existsSync } from "node:fs";
import { expect, type Page, test } from "@playwright/test";
import type { TestHooks } from "../src/app";
import type { Vec3 } from "../src/types";

declare global {
  interface Window {
    __app?: TestHooks;
  }
}

type Rgb = [number, number, number];

const WALL: Vec3 = [-3, 2.5, -4];
// Bar "a", the leftmost of the placeholder's five: warmer-1 is at (-1.2, 0.9, -3) and bar a stands
// 0.36 m to its left. Every bar is at least 0.24 m tall, so 0.1 m up is inside it.
const BAR_A: Vec3 = [-1.56, 1.0, -3];
const BAR_A_COLOUR: Rgb = [0x4e, 0x79, 0xa7]; // d3.schemeTableau10[0], the colour of its group

const isWallBlue = ([r, g, b]: Rgb) => b > r + 60 && b > g + 20;
const near = (a: Rgb, b: Rgb) => a.every((value, i) => Math.abs(value - (b[i] ?? 0)) <= 2);

test.beforeEach(async ({ page }) => {
  await page.clock.install();
});

/** Opens the app and waits until loading has finished, one way or the other. */
async function open(page: Page, query: string) {
  await page.goto(`./?${query}&test`);
  await expect
    .poll(() => page.evaluate(() => window.__app?.state.get().phase ?? "loading"))
    .not.toBe("loading");
}

async function openTestScene(page: Page) {
  await open(page, "scene=test");
  const phase = await page.evaluate(() => window.__app?.state.get().phase);
  // If loading failed, the error panel says why; show it in the test's failure message.
  expect(phase, await page.locator(".app-panel").allInnerTexts().then(String)).toBe("ready");
}

function pixel(page: Page, point: Vec3): Promise<Rgb> {
  return page.evaluate((p) => window.__app?.pixelAt(p) ?? [0, 0, 0], point);
}

async function enter(page: Page) {
  await page.getByRole("button", { name: "Enter" }).click();
}

test("1. the test scene loads and draws the splats and a known bar", async ({ page }) => {
  await openTestScene(page);
  await expect.poll(async () => isWallBlue(await pixel(page, WALL))).toBe(true);
  await expect.poll(async () => near(await pixel(page, BAR_A), BAR_A_COLOUR)).toBe(true);
});

test("2. a real click on a bar selects it", async ({ page }) => {
  await openTestScene(page);
  await enter(page);
  await expect.poll(async () => near(await pixel(page, BAR_A), BAR_A_COLOUR)).toBe(true);

  const at = await page.evaluate((p) => window.__app?.project(p), BAR_A);
  if (!at) throw new Error("no window.__app");
  // Press and release in one place: 5 px of travel would make it a drag, which looks around.
  await page.mouse.move(at.x, at.y);
  await page.mouse.down();
  await page.mouse.up();
  await expect
    .poll(() => page.evaluate(() => window.__app?.state.get().selection))
    .toEqual({ layer: "bars", key: "a" });

  // The same press, dragged 100 px to the left, turns the view to the left and selects nothing.
  await page.evaluate(() => window.__app?.state.set({ selection: null }));
  const yaw = await page.evaluate(() => window.__app?.nav?.pose.yaw ?? Number.NaN);
  await page.mouse.down();
  await page.mouse.move(at.x - 100, at.y, { steps: 10 });
  await page.mouse.up();
  await expect.poll(() => page.evaluate(() => window.__app?.nav?.pose.yaw)).toBeGreaterThan(yaw);
  expect(await page.evaluate(() => window.__app?.state.get().selection)).toBeNull();
});

test("3. holding the up arrow for one second walks forward into the zone", async ({ page }) => {
  await openTestScene(page);
  await enter(page); // the page fills the viewport, so "enter" focuses the canvas
  await expect(page.locator("canvas")).toBeFocused();

  const pose = () => page.evaluate(() => ({ ...window.__app?.nav?.pose }));
  const before = await pose();
  expect(await page.evaluate(() => window.__app?.state.get().zone)).toBeNull();

  // From here on the page's time moves only when the test moves it.
  await page.clock.pauseAt((await page.evaluate(() => Date.now())) + 1000);
  await page.keyboard.down("ArrowUp");
  await page.clock.runFor(1000);
  await page.keyboard.up("ArrowUp");

  const after = await pose();
  // Spawn faces -Z (yaw 0): forward is -Z. Walking speed is 1.6 m/s.
  expect(after.x).toBeCloseTo(before.x ?? Number.NaN, 6);
  expect(after.z).toBeLessThan((before.z ?? 0) - 1);
  expect(await page.evaluate(() => window.__app?.state.get().zone)).toBe("line");
});

test("4. without WebGL 2 the fallback panel shows instead of the scene", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(HTMLCanvasElement.prototype, "getContext", { value: () => null });
  });
  await page.goto("./?scene=test&test");
  await expect(page.getByText("WebGL 2")).toBeVisible();
  await expect(page.locator("canvas")).toHaveCount(0);
});

// ---- Lane A's failure modes (§9), beyond the four smoke tests of §11

test("a scene that does not exist shows an error panel naming its URL", async ({ page }) => {
  await open(page, "scene=missing");
  expect(await page.evaluate(() => window.__app?.state.get().phase)).toBe("error");
  await expect(page.locator(".app-panel")).toContainText("scenes/missing/scene.json");
});

test("a lost WebGL context stops the scene and offers a reload", async ({ page }) => {
  await openTestScene(page);
  await page.evaluate(() => {
    // The same context three.js created; this extension exists to simulate a GPU reset.
    const gl = document.querySelector("canvas")?.getContext("webgl2");
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
  });
  await expect(page.getByRole("button", { name: "Reload" })).toBeVisible();
});

test("the dev scene loads (needs `just assets-pull` before the build)", async ({ page }) => {
  test.skip(!existsSync("public/scenes/dev/fireplace.spz"), "run `just assets-pull` first");
  await open(page, "scene=dev");
  expect(await page.evaluate(() => window.__app?.state.get().phase)).toBe("ready");
  // The spawn view looks at the fire, which is bright yellow.
  await expect.poll(async () => (await pixel(page, [0.3, 0.8, -1.6]))[0]).toBeGreaterThan(150);
});
