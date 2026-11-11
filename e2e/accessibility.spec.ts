// Browser tests of what the library does for accessibility (agents/d3-scene.md §9): the start
// screen and its choices, the twins that let a keyboard and a screen reader reach 3D marks, the
// on-screen move buttons, and an automated check of the page against WCAG 2.2 AA.
//
// An automated check finds only some kinds of failure (missing names, bad roles, contrast it can
// measure). docs/accessibility.md lists what has to be checked by a person.

import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";
import { BAR_A, enter, isWallBlue, openTestScene, pixel, project, WALL } from "./helpers";

test.beforeEach(async ({ page }) => {
  await page.clock.install(); // d3's transitions run on Playwright's clock (see smoke.spec.ts)
});

/** The rules axe files under WCAG 2.0, 2.1 and 2.2, levels A and AA. */
const WCAG_AA = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

/** What axe found wrong, as short lines for a failure message. */
async function violations(page: Page): Promise<string[]> {
  const results = await new AxeBuilder({ page }).withTags(WCAG_AA).analyze();
  return results.violations.map(
    (violation) =>
      `${violation.id}: ${violation.help} (${violation.nodes.map((node) => node.target).join("; ")})`,
  );
}

const pose = (page: Page) => page.evaluate(() => ({ ...window.__scene?.walk.pose() }));
const marks = (page: Page) => page.locator(".d3s-marks");

test("the start screen and the scene behind it pass axe's WCAG 2.2 AA rules", async ({ page }) => {
  await openTestScene(page);
  expect(await violations(page)).toEqual([]);

  await enter(page);
  await expect(page.locator(".demo-bar-chart rect")).toHaveCount(5);
  expect(await violations(page)).toEqual([]);

  // With every choice switched on: the move buttons and the high-contrast styles.
  await page.getByRole("button", { name: "Accessibility" }).click();
  await page.getByLabel("More contrast").check();
  await page.getByLabel("On-screen move buttons").check();
  expect(await violations(page)).toEqual([]);
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("group", { name: "Move" })).toBeVisible();
  expect(await violations(page)).toEqual([]);
});

test("the start screen is a dialog that holds the keyboard until the reader starts", async ({
  page,
}) => {
  await openTestScene(page);
  const dialog = page.getByRole("dialog", { name: "Placeholder room" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Start" })).toBeFocused();

  // Everything behind it is inert, and the arrow keys do not walk the scene.
  for (const layer of [".d3s-marks", ".d3s-overlay", ".d3s-controls"]) {
    await expect(page.locator(layer)).toHaveAttribute("inert", "");
  }
  const before = await pose(page);
  await page.keyboard.down("ArrowUp");
  await page.clock.runFor(500);
  await page.keyboard.up("ArrowUp");
  expect(await pose(page)).toEqual(before);

  // Starting removes it, frees the scene, and puts the keyboard on the 3D view.
  await page.keyboard.press("Enter");
  await expect(dialog).toHaveCount(0);
  await expect(page.locator(".d3s-overlay")).not.toHaveAttribute("inert", "");
  await expect(marks(page)).toBeFocused();
});

test("Tab reaches a 3D bar, focus acts as hover, and Enter selects it", async ({ page }) => {
  await openTestScene(page);
  await enter(page);
  await expect(page.locator(".demo-bar-chart rect")).toHaveCount(5);

  // The first Tab from the 3D view lands on the first mark that can be clicked: bar a.
  await page.keyboard.press("Tab");
  const twin = marks(page).getByRole("button", { name: /^Bar a: \d+$/ });
  await expect(twin).toBeFocused();

  // The focus ring is drawn where the bar is: the twin's box holds a point inside the bar.
  const at = await project(page, BAR_A);
  await expect
    .poll(async () => {
      const box = await twin.boundingBox();
      return (
        box !== null &&
        at.x >= box.x &&
        at.x <= box.x + box.width &&
        at.y >= box.y &&
        at.y <= box.y + box.height
      );
    })
    .toBe(true);

  // Focus on the 3D bar does what hovering it does: the same row lights up in the 2D chart.
  await expect(page.locator(".demo-bar-chart rect").first()).toHaveAttribute("fill", "white");

  await page.keyboard.press("Enter");
  await expect.poll(() => page.evaluate(() => window.__scene?.selected)).toBe("a");

  // Tab again moves to bar b, and the highlight follows.
  await page.keyboard.press("Tab");
  await expect(marks(page).getByRole("button", { name: /^Bar b: \d+$/ })).toBeFocused();
  await expect(page.locator(".demo-bar-chart rect").nth(1)).toHaveAttribute("fill", "white");
});

test("a mark that takes the focus while out of view is turned to", async ({ page }) => {
  await openTestScene(page);
  await enter(page);
  // Face away from the counter, then Tab to bar a.
  await page.evaluate(() => {
    const scene = window.__scene;
    scene?.camera.call(scene.walk.to, { x: 0, z: 0.5, yaw: Math.PI, pitch: 0 });
  });
  const sees = () => page.evaluate((p) => window.__scene?.walk.sees(p), BAR_A);
  await expect.poll(sees).toBe(false);

  await marks(page).focus();
  await page.keyboard.press("Tab");
  await expect(marks(page).getByRole("button", { name: /^Bar a: \d+$/ })).toBeFocused();
  await expect.poll(sees).toBe(true);
});

test("more contrast dims the scan behind the marks and is remembered", async ({ page }) => {
  await openTestScene(page);
  await expect.poll(async () => isWallBlue(await pixel(page, WALL))).toBe(true);
  const [, , blue] = await pixel(page, WALL);

  // Switched on the start screen, it applies at once, behind the dialog.
  await page.getByLabel("More contrast").check();
  await expect.poll(async () => (await pixel(page, WALL))[2]).toBeLessThan(blue * 0.7);
  await expect(page.locator("#app")).toHaveAttribute("data-contrast", "more");

  // The choice is kept for the next visit.
  await page.reload();
  await expect(page.getByLabel("More contrast")).toBeChecked();
  await expect(page.getByLabel("Reduce motion")).not.toBeChecked();
});

test("the move buttons walk while held, and the list of places goes to one", async ({ page }) => {
  await openTestScene(page);
  await page.getByLabel("On-screen move buttons").check();
  await enter(page);

  // Held down, "Walk forward" walks as its arrow key does; let go, it stops.
  const forward = page.getByRole("button", { name: "Walk forward" });
  const before = await pose(page);
  await forward.hover();
  await page.mouse.down();
  await expect.poll(async () => (await pose(page)).z).toBeLessThan((before.z ?? 0) - 0.3);
  await page.mouse.up();
  const stopped = await pose(page);
  await page.clock.runFor(300);
  expect(await pose(page)).toEqual(stopped);

  // A place chosen from the list is walked to: here the view "counter", at x = -1.2.
  await page.getByLabel("Go to").selectOption({ label: "At the counter, facing warmer 1" });
  await expect.poll(async () => (await pose(page)).x).toBeCloseTo(-1.2, 3);

  // The choice can be changed later: the Accessibility button reopens the same switches, and
  // closing the dialog gives the keyboard back to the button.
  const settings = page.getByRole("button", { name: "Accessibility" });
  await settings.click();
  await page.getByLabel("On-screen move buttons").uncheck();
  await page.keyboard.press("Escape");
  await expect(forward).toHaveCount(0);
  await expect(settings).toBeFocused();
});

test("move controls handle a tap between frames and can look vertically", async ({ page }) => {
  await openTestScene(page);
  await page.getByLabel("On-screen move buttons").check();
  // Tab cycles inside the dialog instead of escaping to the page's skip link.
  await page.getByRole("button", { name: "Start" }).focus();
  await page.keyboard.press("Tab");
  await expect(page.getByLabel("Reduce motion")).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(page.getByRole("button", { name: "Start" })).toBeFocused();
  await enter(page);
  await page.clock.pauseAt((await page.evaluate(() => Date.now())) + 1000);
  const before = await pose(page);
  await page.getByRole("button", { name: "Walk forward" }).evaluate((button) => {
    button.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }));
    button.dispatchEvent(new PointerEvent("pointerup", { bubbles: true }));
    button.dispatchEvent(new MouseEvent("click", { bubbles: true, detail: 1 }));
  });
  await page.clock.runFor(100);
  expect((await pose(page)).z).toBeLessThan(before.z ?? 0);
  await page.clock.runFor(400);
  const stopped = await pose(page);
  await page.clock.runFor(100);
  expect(await pose(page)).toEqual(stopped);

  await page.getByRole("button", { name: "Look up" }).click();
  await page.clock.runFor(300);
  expect((await pose(page)).pitch).toBeCloseTo(Math.PI / 12, 6);
  await page.getByRole("button", { name: "Look down" }).click();
  await page.clock.runFor(300);
  expect((await pose(page)).pitch).toBeCloseTo(0, 6);
});

test.describe("when the browser asks for reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("the choice starts switched on, and a guided camera move is a cut", async ({ page }) => {
    await openTestScene(page);
    await expect(page.getByLabel("Reduce motion")).toBeChecked();
    await enter(page);

    // From here on the page's time moves only when the test moves it.
    await page.clock.pauseAt((await page.evaluate(() => Date.now())) + 1000);
    await page.evaluate(() => window.__scene?.goTo("counter"));
    // The move is asked to take 900 ms. A twentieth of a second later it is already over.
    await page.clock.runFor(50);
    expect((await pose(page)).x).toBeCloseTo(-1.2, 6);
    expect((await pose(page)).z).toBeCloseTo(-1.4, 6);
  });
});
