// The demo article (src/pages/DemoArticle.ts) from the production build: text and a chart in the
// page, and a 3D view that stays put while steps of text scroll past it.
//
// Everything is checked through the page's own DOM: the article's chart and the chart in the
// hall's panel are both SVG, and both are drawn from the same state as the 3D bars.

import { expect, type Page, test } from "@playwright/test";

/** The bars of the chart in the article's text, and of the chart in the hall view's panel. */
const figureBars = (page: Page) => page.locator("figure .demo-bar-chart rect");
const hallBars = (page: Page) => page.locator(".scene-view .demo-bar-chart rect");

async function openArticle(page: Page) {
  await page.goto("./?page=article");
  await expect(page.locator(".scene-view")).toHaveAttribute("data-phase", "ready");
}

test("the text and its chart are on the page, and the hall loads without an entry panel", async ({
  page,
}) => {
  await openArticle(page);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(figureBars(page)).toHaveCount(5);
  await expect(hallBars(page)).toHaveCount(5);
  await expect(page.getByRole("button", { name: "Enter" })).toHaveCount(0);
});

test("scrolling to a step makes it active and redraws both charts with that step's rows", async ({
  page,
}) => {
  await openArticle(page);
  const steps = page.locator(".scroll-step");
  await expect(steps).toHaveCount(3);

  // Step two shows three rows; the two that leave shrink away first.
  await steps.nth(1).evaluate((step) => step.scrollIntoView({ block: "center" }));
  await expect(steps.nth(1)).toHaveClass(/active/);
  await expect(steps.nth(0)).not.toHaveClass(/active/);
  await expect(figureBars(page)).toHaveCount(3);
  await expect(hallBars(page)).toHaveCount(3);

  // Step three shows six.
  await steps.nth(2).evaluate((step) => step.scrollIntoView({ block: "center" }));
  await expect(steps.nth(2)).toHaveClass(/active/);
  await expect(figureBars(page)).toHaveCount(6);
  await expect(hallBars(page)).toHaveCount(6);
});

test("hovering a bar in the article highlights the same row in the hall, and back", async ({
  page,
}) => {
  await openArticle(page);
  await figureBars(page).nth(1).hover();
  await expect(figureBars(page).nth(1)).toHaveAttribute("fill", "white");
  await expect(hallBars(page).nth(1)).toHaveAttribute("fill", "white");

  // The other way: a hover inside the hall view reaches the article's chart.
  await page.locator(".scrolly-view").scrollIntoViewIfNeeded();
  await hallBars(page).nth(3).hover();
  await expect(figureBars(page).nth(3)).toHaveAttribute("fill", "white");
  await expect(figureBars(page).nth(1)).not.toHaveAttribute("fill", "white");
});
