// Browser tests of the built site. The example article uses every feature of the template,
// so it is what these tests load.

import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const wcag = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

test("every cell in the example draws, and nothing is logged as an error", async ({ page }) => {
  const problems: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(message.text());
  });
  page.on("pageerror", (error) => problems.push(error.message));

  await page.goto("/example/");

  const cells = page.locator(".cell");
  await expect(cells).toHaveCount(6);
  await expect(page.locator('.cell[data-status="ready"]')).toHaveCount(6);
  expect(problems).toEqual([]);
});

test("selecting an item in one figure selects it in the other, and in the prose", async ({
  page,
}) => {
  await page.goto("/example/");
  const barC = page.getByRole("button", { name: "Item C, value 87" });
  const rowC = page.getByRole("button", { name: "Item C share 16" });

  await barC.click();
  await expect(barC).toHaveAttribute("aria-pressed", "true");
  await expect(rowC).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("Selected item: C.")).toBeVisible();

  // The same from the keyboard, in the other figure: Enter on the row clears the selection.
  await rowC.focus();
  await page.keyboard.press("Enter");
  await expect(barC).toHaveAttribute("aria-pressed", "false");
  await expect(page.getByText("Selected item: none.")).toBeVisible();
});

test("the example has no accessibility violations", async ({ page }) => {
  await page.goto("/example/");
  await expect(page.locator('.cell[data-status="ready"]')).toHaveCount(6);
  // Put the page in a state with a selection and an open "View source".
  await page.getByRole("button", { name: "Item C, value 87" }).click();
  await page.getByText("View source").click();

  const article = await new AxeBuilder({ page }).withTags(wcag).analyze();
  expect(article.violations).toEqual([]);

  // A modal dialog hides the rest of the page from assistive technology, so check it too.
  await page.getByRole("button", { name: "Acknowledgements" }).click();
  const acknowledgements = page.getByRole("dialog", { name: "Acknowledgements" });
  await expect(acknowledgements).toBeVisible();
  // The dialog fades in. Its colours are only final once that animation has finished.
  await acknowledgements.evaluate((element) =>
    Promise.all(element.getAnimations().map((animation) => animation.finished)),
  );
  const dialog = await new AxeBuilder({ page }).withTags(wcag).analyze();
  expect(dialog.violations).toEqual([]);
});

test("the article itself renders and has no accessibility violations", async ({ page }) => {
  const problems: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(message.text());
  });
  page.on("pageerror", (error) => problems.push(error.message));

  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const cells = page.locator(".cell");
  const count = await cells.count();
  expect(count).toBeGreaterThan(0);
  await expect(page.locator('.cell[data-status="ready"]')).toHaveCount(count, { timeout: 20_000 });
  expect(problems).toEqual([]);

  // checked again with a filter pane open and a time range picked
  await page
    .getByRole("button", { name: /^Filters/ })
    .first()
    .click();
  await page.getByRole("textbox", { name: "From" }).first().fill("2026-09-15");
  await expect(page.locator('.cell[data-status="ready"]')).toHaveCount(count);
  // a cut-out in the piles has the area of its count and lies against its neighbours
  // so the smallest cannot have 24px to themselves: their size is the data (WCAG 2.5.8, essential)
  // every other rule still checks them
  const results = await new AxeBuilder({ page }).withTags(wcag).exclude(".heap-item").analyze();
  expect(results.violations).toEqual([]);
  const cutOuts = await new AxeBuilder({ page })
    .withTags(wcag)
    .include(".heap-item")
    .disableRules(["target-size"])
    .analyze();
  expect(cutOuts.violations).toEqual([]);
});

test("picking a hall in one chart of the article leaves the other charts alone", async ({
  page,
}) => {
  await page.goto("/");
  const stern = page.getByRole("button", { name: "Stern", exact: true });
  const filters = page.getByRole("button", { name: /^Filters/ });
  await stern.click();
  await expect(stern).toHaveAttribute("aria-pressed", "true");
  await expect(filters.last()).toContainText("Stern");
  await expect(filters.first()).toContainText("all halls");

  // the same click again goes back to every hall
  await stern.click();
  await expect(filters.last()).toContainText("all halls");
});
