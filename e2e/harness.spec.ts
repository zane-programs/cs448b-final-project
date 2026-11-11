// The renderer and scene loader on a real GPU, through the dev-only page e2e/harness/ (no
// SceneView, no scene nodes, no navigation). The camera stands at the test scene's spawn, (0, 1.6, 0.5), looking
// along -Z at the counter and the back wall; tools/scripts/make-test-scene.mjs says where each surface is.
//
// Why every pixel check polls: Spark draws nothing until a worker has sorted the splats by depth,
// which takes from under a second to several seconds depending on the machine's load. A fixed wait
// would be either too short or slow; polling stops as soon as the picture is there.

import { expect, type Page, test } from "@playwright/test";
import type { Vec3 } from "../src/scenegraph/Manifest";
import type { Harness } from "./harness/harness";

declare global {
  interface Window {
    __harness?: Harness;
  }
}

type Rgb = [number, number, number];

const WALL: Vec3 = [-3, 2.5, -4];
const SCANNED_OBJECT: Vec3 = [1.75, 1.075, -3]; // the block the "scanned-object" cutout removes

const isWallBlue = ([r, g, b]: Rgb) => b > r + 60 && b > g + 20;
const isRed = ([r, g]: Rgb) => r > 150 && g < 120; // the scanned object; nothing else is red
const isMagenta = ([r, g, b]: Rgb) => r > 200 && g < 80 && b > 200; // the boxes added below

async function open(page: Page, scene = "test") {
  await page.goto(`e2e/harness/?scene=${scene}`);
  await expect.poll(() => page.evaluate(() => window.__harness?.ready)).toBe(true);
}

function pixel(page: Page, point: Vec3): Promise<Rgb> {
  return page.evaluate((p) => window.__harness?.pixelAt(p) ?? [0, 0, 0], point);
}

/** Waits until the back wall shows its own blue, not just "something other than empty". */
async function waitForSplats(page: Page) {
  await expect.poll(async () => isWallBlue(await pixel(page, WALL))).toBe(true);
}

test("loads every file the test scene names", async ({ page }) => {
  await open(page);
  const result = await page.evaluate(() => {
    const h = window.__harness;
    return {
      error: h?.error,
      stages: h?.stages,
      models: h?.modelIds,
      // The proxy is a floor at y = 0 and a counter whose top is at y = 0.9.
      toFloor: h?.proxyDistanceBelow([0, 2, 0]),
      toCounter: h?.proxyDistanceBelow([0, 2, -3]),
    };
  });
  expect(result.error).toBeNull();
  expect(result.stages?.at(-1)).toBe("Loading the scene: 3 of 3 files");
  expect(result.models).toEqual(["tray"]);
  expect(result.toFloor).toBeCloseTo(2, 3);
  expect(result.toCounter).toBeCloseTo(1.1, 3);
});

test("draws the splats", async ({ page }) => {
  await open(page);
  await waitForSplats(page);
});

test("a cutout removes splats, and toggles at runtime", async ({ page }) => {
  await open(page);
  await waitForSplats(page);
  // scene.json enables the cutout, so the scanned object is gone from the start.
  expect(isRed(await pixel(page, SCANNED_OBJECT))).toBe(false);

  await page.evaluate(() => window.__harness?.setCutout("scanned-object", false));
  await expect.poll(async () => isRed(await pixel(page, SCANNED_OBJECT))).toBe(true);

  await page.evaluate(() => window.__harness?.setCutout("scanned-object", true));
  await expect.poll(async () => isRed(await pixel(page, SCANNED_OBJECT))).toBe(false);
});

test("opaque meshes and splats hide each other in both directions", async ({ page }) => {
  await open(page);
  const inFront: Vec3 = [-2.5, 2.2, -3.6]; // between the camera and the back wall
  const behind: Vec3 = [2.5, 2.2, -4.6]; // on the far side of the back wall
  await waitForSplats(page);
  await page.evaluate(
    (boxes) => {
      for (const center of boxes) window.__harness?.addBox(center, 0.3, "#ff00ff");
    },
    [inFront, behind],
  );

  expect(await pixel(page, inFront)).toEqual([255, 0, 255]);
  expect(isMagenta(await pixel(page, behind))).toBe(false);

  // The box behind the wall is there; only the splats were hiding it. Spark picks up the change of
  // visibility in a later frame, hence the poll.
  await page.evaluate(() => window.__harness?.setSplatsVisible(false));
  await expect.poll(() => pixel(page, behind)).toEqual([255, 0, 255]);
});

test("a blended mesh draws after the splats, so it shows even behind a wall", async ({ page }) => {
  await open(page);
  const inFront: Vec3 = [-2.5, 2.2, -3.6];
  const behind: Vec3 = [2.5, 2.2, -4.6];
  await waitForSplats(page);
  await page.evaluate(
    (boxes) => {
      for (const center of boxes) window.__harness?.addBox(center, 0.3, "#ff00ff", 0.5);
    },
    [inFront, behind],
  );
  // Half magenta over the blue wall, in both places (§2.3 rule 2). Had the box drawn before the
  // splats, the wall would cover the one behind it.
  const tinted = ([r, g, b]: Rgb) => r > 120 && g < 90 && b > 150;
  expect(tinted(await pixel(page, inFront))).toBe(true);
  expect(tinted(await pixel(page, behind))).toBe(true);
});

test("the drawing buffer and the camera follow the container's size", async ({ page }) => {
  await open(page);
  const measure = () =>
    page.evaluate(() => {
      const canvas = document.querySelector("canvas");
      const camera = window.__harness?.camera;
      return {
        css: [canvas?.clientWidth, canvas?.clientHeight],
        bufferAspect: canvas ? canvas.width / canvas.height : 0,
        aspect: camera?.aspect,
        fov: camera?.fov,
      };
    });
  expect(await measure()).toEqual({ css: [600, 400], bufferAspect: 1.5, aspect: 1.5, fov: 60 });

  // A portrait container gets the wider vertical field of view.
  await page.evaluate(() => {
    const stage = document.querySelector<HTMLElement>("#stage");
    stage?.style.setProperty("width", "300px");
    stage?.style.setProperty("height", "500px");
  });
  await expect.poll(measure).toEqual({ css: [300, 500], bufferAspect: 0.6, aspect: 0.6, fov: 75 });
});

test("a scene that does not exist fails with its URL", async ({ page }) => {
  await open(page, "missing");
  const error = await page.evaluate(() => window.__harness?.error);
  expect(error).toContain("/scenes/missing/scene.json");
});
