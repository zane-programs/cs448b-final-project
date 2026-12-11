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

  // the acknowledgements are closed at first, so open them from the keyboard and check again
  const summary = page.locator(".acknowledgements summary");
  await summary.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(".acknowledgements")).toHaveAttribute("open", "");
  await expect(page.getByRole("heading", { name: "Data", level: 3 })).toBeVisible();
  const opened = await new AxeBuilder({ page }).withTags(wcag).analyze();
  expect(opened.violations).toEqual([]);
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
  const filters = page.getByRole("button", { name: /^Filters/ });
  await filters.last().click();
  await page
    .getByRole("button", { name: /^Dining halls/ })
    .last()
    .click();
  const stern = page.getByRole("checkbox", { name: "Stern", exact: true }).last();
  await stern.uncheck();
  await expect(filters.last()).not.toContainText("all halls");
  await expect(filters.first()).toContainText("all halls");

  // ticking it again goes back to every hall
  await stern.check();
  await expect(filters.last()).toContainText("all halls");
});
