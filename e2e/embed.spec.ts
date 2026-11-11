// A 3D view goes into any box (agents/web-app-spec.md §4.4). On the dev-only page e2e/embed/: two
// views in 600 × 400 boxes on a page that scrolls. Neither may take the wheel or the keyboard
// until it is clicked, and each must run on its own.

import { expect, test } from "@playwright/test";
import type { SceneView } from "../src/engine/SceneView";

declare global {
  interface Window {
    __views?: SceneView[];
  }
}

// A point of the 600 × 400 canvas that no panel covers: in a box this narrow the panels stack along
// the bottom, and the top panel is a thin bar.
const CLEAR = { x: 300, y: 130 };

test("two views on a scrolling page run, and take input only once clicked", async ({ page }) => {
  await page.goto("e2e/embed/");
  await expect
    .poll(() => page.evaluate(() => window.__views?.map((view) => view.phase)))
    .toEqual(["ready", "ready"]);
  for (const side of ["#left", "#right"]) {
    await page.locator(side).getByRole("button", { name: "Enter" }).click();
  }
  const left = page.locator("#left canvas");
  const right = page.locator("#right canvas");
  const z = () => page.evaluate(() => window.__views?.map((view) => view.scene?.nav.pose.z) ?? []);
  const scrollY = () => page.evaluate(() => window.scrollY);
  const start = await z();

  // Not focused: the wheel over a scene and the arrow keys scroll the page and move nobody.
  await expect(left).not.toBeFocused();
  await left.hover({ position: CLEAR });
  await page.mouse.wheel(0, 200);
  await expect.poll(scrollY).toBeGreaterThan(0);
  const afterWheel = await scrollY();
  await page.keyboard.press("ArrowDown");
  await expect.poll(scrollY).toBeGreaterThan(afterWheel);
  expect(await z()).toEqual(start);

  // Clicked: the left scene takes the arrow keys and the wheel; the page stays put, and the right
  // scene does not move.
  await left.click({ position: CLEAR });
  await expect(left).toBeFocused();
  await page.keyboard.down("ArrowUp");
  await expect.poll(async () => (await z())[0]).toBeLessThan((start[0] ?? 0) - 0.1);
  await page.keyboard.up("ArrowUp");
  const walked = await z();
  const pageAt = await scrollY();
  await page.mouse.wheel(0, -200); // wheel up walks forward
  await expect.poll(async () => (await z())[0]).toBeLessThan(walked[0] ?? 0);
  expect(await scrollY()).toBe(pageAt);
  expect((await z())[1]).toBe(start[1]);

  // Clicking the right scene moves the keyboard there: the left one no longer walks.
  await right.click({ position: CLEAR });
  await expect(right).toBeFocused();
  const before = await z();
  await page.keyboard.down("ArrowUp");
  await expect.poll(async () => (await z())[1]).toBeLessThan((start[1] ?? 0) - 0.1);
  await page.keyboard.up("ArrowUp");
  expect((await z())[0]).toBe(before[0]);
});
