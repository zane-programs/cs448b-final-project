// Browser tests of the whole site: index.html from the production build, opened with ?test so that
// window.__scene exists. The test scene and the placeholder scene (lib/examples/DemoScene.ts)
// supply known things to look at: five bars on the anchor "warmer-1", a blue back wall, and a "line" trigger
// 2.5 m around the counter.
//
// The page's clock is Playwright's fake one, installed before the page loads, because d3-timer
// captures the clock when it loads (agents/web-app-spec.md §3.6). It runs at real speed until a
// test pauses it. Every pixel check polls: Spark draws nothing until a worker has sorted the splats.

import { existsSync } from "node:fs";
import { expect, type Page, test } from "@playwright/test";
import type { DemoScene } from "../lib/examples/DemoScene";
import type { Vec3 } from "../lib/render/Manifest";

declare global {
  interface Window {
    /** main.ts sets this with ?test, once the scene has loaded. Here it is a placeholder scene. */
    __scene?: DemoScene;
  }
}

/** "loading", "ready" or "error": the scene's element says which, before any scene exists. */
const phase = (page: Page) => page.locator("#app").getAttribute("data-phase");

type Rgb = [number, number, number];

const WALL: Vec3 = [-3, 2.5, -4];
// Bar "a", the leftmost of the demo's five: warmer-1 is at (-1.2, 0.9, -3) and bar a stands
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
  await expect.poll(() => phase(page)).not.toBe("loading");
}

async function openTestScene(page: Page) {
  await open(page, "scene=test");
  // If loading failed, the message on the page says why; show it in the test's failure message.
  expect(await phase(page), await page.locator(".d3s-message").allInnerTexts().then(String)).toBe(
    "ready",
  );
  await expect.poll(() => page.evaluate(() => window.__scene !== undefined)).toBe(true);
}

function pixel(page: Page, point: Vec3): Promise<Rgb> {
  return page.evaluate((p) => window.__scene?.view.pixelAt(p) ?? [0, 0, 0], point);
}

/** Leaves the start screen, which every scene opens behind. */
async function enter(page: Page) {
  await page.getByRole("button", { name: "Start" }).click();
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

  const at = await page.evaluate((p) => window.__scene?.view.project(p), BAR_A);
  if (!at) throw new Error("no window.__scene");
  // Press and release in one place: 5 px of travel would make it a drag, which looks around.
  await page.mouse.move(at.x, at.y);
  await page.mouse.down();
  await page.mouse.up();
  await expect.poll(() => page.evaluate(() => window.__scene?.selected)).toBe("a");

  // The same press, dragged 100 px to the left, turns the view to the left and selects nothing.
  await page.evaluate(() => window.__scene?.select("a")); // the same id again clears it
  const yaw = await page.evaluate(() => window.__scene?.walk.pose().yaw ?? Number.NaN);
  await page.mouse.down();
  await page.mouse.move(at.x - 100, at.y, { steps: 10 });
  await page.mouse.up();
  await expect
    .poll(() => page.evaluate(() => window.__scene?.walk.pose().yaw))
    .toBeGreaterThan(yaw);
  expect(await page.evaluate(() => window.__scene?.selected)).toBeNull();
});

test("3. holding the up arrow for one second walks forward into the zone", async ({ page }) => {
  await openTestScene(page);
  await enter(page); // starting gives the scene the keyboard focus
  await expect(page.locator("canvas")).toBeFocused();

  const pose = () => page.evaluate(() => ({ ...window.__scene?.walk.pose() }));
  const before = await pose();
  expect(await page.evaluate(() => window.__scene?.walk.zone())).toBeNull();

  // From here on the page's time moves only when the test moves it.
  await page.clock.pauseAt((await page.evaluate(() => Date.now())) + 1000);
  await page.keyboard.down("ArrowUp");
  await page.clock.runFor(1000);
  await page.keyboard.up("ArrowUp");

  const after = await pose();
  // Spawn faces -Z (yaw 0): forward is -Z. Walking speed is 1.6 m/s.
  expect(after.x).toBeCloseTo(before.x ?? Number.NaN, 6);
  expect(after.z).toBeLessThan((before.z ?? 0) - 1);
  expect(await page.evaluate(() => window.__scene?.walk.zone())).toBe("line");
  // The scene shows the zone as a line of text over the view, outside every panel.
  await expect(page.locator(".demo-banner")).toHaveText("You are at: Placeholder serving line");
});

test("with the focus on a button in a panel, the arrow keys still walk", async ({ page }) => {
  await openTestScene(page);
  await enter(page);

  const button = page.getByRole("button", { name: "New numbers" });
  await button.click();
  await expect(page.locator(".demo-bar-chart rect")).toHaveCount(3);
  await expect(button).toBeFocused();

  const z = () => page.evaluate(() => window.__scene?.walk.pose().z ?? Number.NaN);
  const before = await z();
  await page.keyboard.down("ArrowUp");
  await expect.poll(z).toBeLessThan(before - 0.2);
  await page.keyboard.up("ArrowUp");
});

test("the list in the left panel is drawn from the same rows and scrolls by itself", async ({
  page,
}) => {
  await openTestScene(page);
  await enter(page);
  const rows = page.locator(".demo-row");
  await expect(rows).toHaveCount(5);
  // Five rows are more than the pane shows at once.
  const list = page.locator(".demo-row-list");
  expect(await list.evaluate((el) => el.scrollHeight > el.clientHeight)).toBe(true);
  await list.hover();
  await page.mouse.wheel(0, 200);
  await expect.poll(() => list.evaluate((el) => el.scrollTop)).toBeGreaterThan(0);

  // Hovering a row of the list highlights the same row of the chart.
  await rows.nth(4).hover();
  await expect(page.locator(".demo-bar-chart rect").nth(4)).toHaveAttribute("fill", "white");
});

test("an <html> node is real HTML, placed where its 3D position projects", async ({ page }) => {
  await openTestScene(page);
  await enter(page);
  // The caption is an <html> node 1.45 m above the anchor "warmer-1", which is at (-1.2, 0.9, -3).
  const caption = page.locator(".demo-caption");
  await expect(caption).toHaveText("Placeholder bars");
  const above: Vec3 = [-1.2, 2.35, -3];
  const expected = await page.evaluate((p) => window.__scene?.view.project(p), above);
  if (!expected) throw new Error("no window.__scene");
  await expect
    .poll(async () => {
      const box = await caption.boundingBox();
      if (!box) return Number.POSITIVE_INFINITY;
      return Math.hypot(box.x + box.width / 2 - expected.x, box.y + box.height / 2 - expected.y);
    })
    .toBeLessThan(3);

  // Its content is joined to the same state as everything else: hovering a row names that row.
  await page.locator(".demo-row").first().hover();
  await expect(caption).toHaveText(/^a: \d+$/);
});

test("a Markdown explainer fills its values, draws its D3 block and reports its links", async ({
  page,
}) => {
  await openTestScene(page);
  await enter(page);
  const explainer = page.locator(".demo-explainer");

  // {{count}} comes from the datum the scene binds, and follows it.
  await expect(explainer.locator('[data-value="count"]')).toHaveText("5");
  await page.getByRole("button", { name: "New numbers" }).click();
  await expect(explainer.locator('[data-value="count"]')).toHaveText("3");

  // The fence became a figure, with its caption, and the block drew one dot per row into it.
  const figure = explainer.locator('figure[data-block="demoDots"]');
  await expect(figure.locator("figcaption")).toHaveText(/drawn by a D3 block/);
  await expect(figure.locator("circle")).toHaveCount(3);

  // Hovering a link to "#b" highlights row b everywhere, the chart included.
  await explainer.getByRole("link", { name: "row b" }).hover();
  await expect(page.locator(".demo-bar-chart rect").nth(1)).toHaveAttribute("fill", "white");

  // Clicking a link to a view named in scene.json walks the camera there: nearer the counter.
  const z = () => page.evaluate(() => window.__scene?.walk.pose().z ?? Number.NaN);
  const before = await z();
  await explainer.getByRole("link", { name: "the counter" }).click();
  await expect.poll(z).toBeLessThan(before - 1);

  // The second section replaces the first, and is the only one a screen reader is given.
  await page.getByRole("button", { name: "Next" }).click();
  await expect(explainer.getByRole("heading", { name: "Sed do eiusmod" })).toBeVisible();
  await expect(explainer.getByRole("heading", { name: "Lorem ipsum" })).toBeHidden();
  await expect(explainer.locator('[data-value="step"]')).toHaveText("2");
});

// Where the placeholder scene's other 3D marks are (lib/examples/DemoScene.ts): everything hangs
// from the anchor "warmer-1" at (-1.2, 0.9, -3).
const TRAY_CORNER: Vec3 = [-0.78, 0.98, -2.75]; // on top of the tray model, in front of the bars
const AXIS_MIDDLE: Vec3 = [-1.7, 1.5, -3]; // halfway up the value axis, a <line>
const BESIDE_AXIS: Vec3 = [-1.9, 1.5, -3]; // the wall, a little to its left
const GAUGE_WEST: Vec3 = [-2.105, 0.945, -2.98]; // on the gauge's ring, on its left side

test("a model, a line, 3D text and a shader-drawn tag are part of the 3D picture", async ({
  page,
}) => {
  await openTestScene(page);
  await enter(page);

  // <model href>: the tray is dark while the reader stands far away...
  const isDark = ([r, g, b]: Rgb) => r < 70 && g < 70 && b < 70;
  const isGold = ([r, g, b]: Rgb) => r > 150 && g > 100 && b < 60;
  await expect.poll(async () => isDark(await pixel(page, TRAY_CORNER))).toBe(true);

  // <line>: two pixels of white over the blue wall make the patch redder than the wall beside it.
  await expect
    .poll(async () => (await pixel(page, AXIS_MIDDLE))[0] - (await pixel(page, BESIDE_AXIS))[0])
    .toBeGreaterThan(40);

  // <text>: the tick's string was painted to a texture, and reads back like any text.
  const tick = await page.evaluate(() => {
    const text = window.__scene?.world.select("text.demo-tick");
    type Painted = { object: { children: { material: { map: { image: { width: number } } } }[] } };
    const node = text?.node() as unknown as Painted;
    return { string: text?.text(), width: node.object.children[0]?.material.map.image.width ?? 0 };
  });
  expect(tick.string).toBe("0");
  expect(tick.width).toBeGreaterThan(10);

  // ...and gold once they stand close: the scene turned the walk's "move" into a state.
  await page.evaluate(() => window.__scene?.goTo("counter"));
  await expect.poll(async () => isGold(await pixel(page, TRAY_CORNER))).toBe(true);

  // A tag of the example's own, drawn by a shader. Selecting row c (value 86) lights most of its
  // ring, the left side included, through a transition of the uniform "u-level".
  const unlit = (await pixel(page, GAUGE_WEST))[0];
  await page.evaluate(() => window.__scene?.select("c"));
  await expect.poll(async () => (await pixel(page, GAUGE_WEST))[0]).toBeGreaterThan(unlit + 60);
});

test("4. without WebGL 2 a message shows instead of the scene", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(HTMLCanvasElement.prototype, "getContext", { value: () => null });
  });
  await page.goto("./?scene=test&test");
  await expect(page.getByText("WebGL 2")).toBeVisible();
  await expect(page.locator("canvas")).toHaveCount(0);
});

// ---- Failure modes (agents/web-app-spec.md §9)

test("a scene.json that fails to load shows a message naming its URL", async ({ page }) => {
  await page.route("**/scenes/test/scene.json", (route) => route.fulfill({ status: 404 }));
  await open(page, "scene=test");
  expect(await phase(page)).toBe("error");
  await expect(page.locator(".d3s-message")).toContainText("scenes/test/scene.json");
});

test("a scene name that main.ts does not list says so on the page", async ({ page }) => {
  await page.goto("./?scene=missing");
  await expect(page.getByText('No scene is called "missing"')).toBeVisible();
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
  expect(await phase(page)).toBe("ready");
  // The spawn view looks down at the demo bars with the fire behind them; the fire is bright yellow.
  await expect.poll(async () => (await pixel(page, [0.3, 0.8, -1.6]))[0]).toBeGreaterThan(150);
});

// ---- The ?debug view and the anchor pick tool (lib/debug/DebugView.ts)
//
// Known places in the test scene (public/scenes/test/scene.json, tools/scripts/make-test-scene.mjs):
// the anchor "warmer-2" sits on the counter at (0, 0.9, -3); the debug model "calibration" is a
// magenta block on the counter, x -0.7…-0.5, y 0.9…1.1, z -3.1…-2.9; the collision proxy's counter
// top is at y = 0.9; the walkable polygon's back side runs along z = -2.2.

const WARMER_2_Y_AXIS: Vec3 = [0, 1.05, -3]; // halfway up the anchor's green +Y axis
const CALIBRATION_FRONT: Vec3 = [-0.6, 1, -2.9]; // the middle of the block's front face
const COUNTER_TOP: Vec3 = [0.6, 0.9, -2.8]; // on the proxy, between two anchors
const WALKABLE_BACK: Vec3 = [0, 0.015, -2.2]; // inside the floor-plan line along that side

const isAxisGreen = ([r, g, b]: Rgb) => g > r + 60 && g > b + 60;
const isCalibration = ([r, g, b]: Rgb) => r > 200 && g < 40 && b > 200;
const isWalkableCyan = ([r, g, b]: Rgb) => g > r + 100 && b > r + 100;

async function openDebugView(page: Page) {
  await open(page, "scene=test&debug");
  expect(await phase(page)).toBe("ready");
  await enter(page);
}

/** A real press and release, in one place, at the point's projected position. */
async function clickAt(page: Page, point: Vec3) {
  const at = await page.evaluate((p) => window.__scene?.view.project(p), point);
  if (!at) throw new Error("no window.__scene");
  await page.mouse.move(at.x, at.y);
  await page.mouse.down();
  await page.mouse.up();
  return at;
}

const pickText = async (page: Page) => (await page.locator(".debug-pick").textContent()) ?? "";

test("?debug draws anchors, debug models and the floor plan where scene.json puts them", async ({
  page,
}) => {
  await openDebugView(page);
  await expect.poll(async () => isAxisGreen(await pixel(page, WARMER_2_Y_AXIS))).toBe(true);
  await expect.poll(async () => isCalibration(await pixel(page, CALIBRATION_FRONT))).toBe(true);

  // The panel switches a layer off and on.
  const anchors = page.getByLabel("Anchors: axes, surfaces, ids");
  await anchors.uncheck();
  await expect.poll(async () => isAxisGreen(await pixel(page, WARMER_2_Y_AXIS))).toBe(false);
  await anchors.check();
  await expect.poll(async () => isAxisGreen(await pixel(page, WARMER_2_Y_AXIS))).toBe(true);

  // The floor near the walkable area's back side is just below the view from the spawn point.
  await page.evaluate(() => {
    const scene = window.__scene;
    scene?.camera.call(scene.walk.to, { x: 0, z: -1, yaw: 0, pitch: -1 });
  });
  await expect.poll(async () => isWalkableCyan(await pixel(page, WALKABLE_BACK))).toBe(true);
});

test("a click on the proxy or a debug model copies its position and normal", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await openDebugView(page);
  // Once the block is drawn, its model has loaded and can be picked.
  await expect.poll(async () => isCalibration(await pixel(page, CALIBRATION_FRONT))).toBe(true);

  const expectPick = async (position: Vec3, normal: Vec3) => {
    const pick = JSON.parse(await pickText(page));
    const [x, y, z] = pick.position;
    expect(Math.hypot(x - position[0], y - position[1], z - position[2])).toBeLessThan(0.01);
    expect(pick.normal).toEqual(normal);
  };

  // The proxy's counter top faces up.
  await clickAt(page, COUNTER_TOP);
  await expect.poll(() => pickText(page)).toContain('"position"');
  await expectPick(COUNTER_TOP, [0, 1, 0]);
  await expect(page.locator(".debug-pick-note")).toContainText("Copied to the clipboard");
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toBe(await pickText(page));

  // The debug model's front face looks back toward the spawn point, along +Z.
  const at = await clickAt(page, CALIBRATION_FRONT);
  await expect.poll(async () => JSON.parse(await pickText(page)).normal).toEqual([0, 0, 1]);
  await expectPick(CALIBRATION_FRONT, [0, 0, 1]);

  // A press dragged 100 px to the right turns the view and picks nothing.
  const before = await pickText(page);
  await page.mouse.down();
  await page.mouse.move(at.x + 100, at.y, { steps: 10 });
  await page.mouse.up();
  await expect.poll(() => page.evaluate(() => window.__scene?.walk.pose().yaw)).toBeLessThan(0);
  expect(await pickText(page)).toBe(before);
});

test("without ?debug the debug view does not exist", async ({ page }) => {
  await openTestScene(page);
  await expect.poll(async () => isWallBlue(await pixel(page, WALL))).toBe(true);
  await expect(page.locator(".debug-panel")).toHaveCount(0);
  expect(isAxisGreen(await pixel(page, WARMER_2_Y_AXIS))).toBe(false);
  expect(isCalibration(await pixel(page, CALIBRATION_FRONT))).toBe(false);
});
