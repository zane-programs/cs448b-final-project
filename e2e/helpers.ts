// What the browser tests of the site share: opening the placeholder scene, leaving the start
// screen, and reading a pixel of the 3D picture.
//
// The page is index.html from the production build, opened with ?test so that window.__scene
// exists. The test scene and the placeholder scene (lib/examples/DemoScene.ts) supply known
// things to look at: five bars on the anchor "warmer-1", a blue back wall, and a "line" trigger
// 2.5 m around the counter.

import { expect, type Page } from "@playwright/test";
import type { DemoScene } from "../lib/examples/DemoScene";
import type { Vec3 } from "../lib/render/Manifest";

declare global {
  interface Window {
    /** main.ts sets this with ?test, once the scene has loaded. Here it is a placeholder scene. */
    __scene?: DemoScene;
  }
}

export type Rgb = [number, number, number];

/** A point on the blue back wall, and how to tell its colour. */
export const WALL: Vec3 = [-3, 2.5, -4];
export const isWallBlue = ([r, g, b]: Rgb) => b > r + 60 && b > g + 20;

// Bar "a", the leftmost of the demo's five: warmer-1 is at (-1.2, 0.9, -3) and bar a stands
// 0.36 m to its left. Every bar is at least 0.24 m tall, so 0.1 m up is inside it.
export const BAR_A: Vec3 = [-1.56, 1.0, -3];
export const BAR_A_COLOUR: Rgb = [0x4e, 0x79, 0xa7]; // d3.schemeTableau10[0], its group's colour

export const near = (a: Rgb, b: Rgb) => a.every((value, i) => Math.abs(value - (b[i] ?? 0)) <= 2);

/** "loading", "ready" or "error": the scene's element says which, before any scene exists. */
export const phase = (page: Page) => page.locator("#app").getAttribute("data-phase");

/** Opens the app and waits until loading has finished, one way or the other. */
export async function open(page: Page, query: string) {
  await page.goto(`./?${query}&test`);
  await expect.poll(() => phase(page)).not.toBe("loading");
}

/** Opens the placeholder scene in the test room. It is left behind its start screen. */
export async function openTestScene(page: Page) {
  await open(page, "scene=test");
  // If loading failed, the message on the page says why; show it in the test's failure message.
  expect(await phase(page), await page.locator(".d3s-message").allInnerTexts().then(String)).toBe(
    "ready",
  );
  await expect.poll(() => page.evaluate(() => window.__scene !== undefined)).toBe(true);
}

/** Leaves the start screen, which every scene opens behind. */
export async function enter(page: Page) {
  await page.getByRole("button", { name: "Start" }).click();
}

/** The colour drawn at a point of the 3D world. Poll it: Spark draws nothing until it has sorted. */
export function pixel(page: Page, point: Vec3): Promise<Rgb> {
  return page.evaluate((p) => window.__scene?.view.pixelAt(p) ?? [0, 0, 0], point);
}

/** Where a point of the 3D world is on the page, in CSS pixels: for moving the mouse there. */
export async function project(page: Page, point: Vec3): Promise<{ x: number; y: number }> {
  const at = await page.evaluate((p) => window.__scene?.view.project(p), point);
  if (!at) throw new Error("no window.__scene");
  return at;
}
