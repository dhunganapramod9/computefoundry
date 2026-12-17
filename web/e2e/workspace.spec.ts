import { test, expect } from "@playwright/test";
test("campus workflow", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  await page.setViewportSize({ width: 1440, height: 920 });
  await page.goto("/");
  const click = async (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await expect(page.locator(".design")).toHaveCount(4);
  await page.locator("canvas").waitFor();
  await page.waitForTimeout(1600);
  await page.screenshot({ path: "test-results/studio.png" });
  await page.getByLabel("Select equipment").selectOption("rack-01");
  await expect(page.getByText("Terminal node")).toBeVisible();
  await page.getByTitle("Focus selection").click();
  await page.getByLabel("Camera").selectOption("Plan");
  await page.getByTitle("Reset view").click();
  await click("Compare");
  await page.getByRole("button", { name: "Open design" }).nth(2).click();
  await expect(page.locator(".active")).toContainText("integrated-783");
  const canvas = page.locator("canvas");
  await canvas.hover();
  const start = Date.now();
  await page.mouse.down();
  await page.mouse.move(870, 420, { steps: 30 });
  await page.mouse.up();
  console.log("783 racks, 30 orbit pointer steps (ms)", Date.now() - start);
  await click("Simulate");
  await click("Run failure");
  await expect(page.locator(".warning")).toContainText("2304 lost");
  await click("Clear");
  await click("Export");
  const pending = page.waitForEvent("download");
  await click("PDF");
  expect(await (await pending).failure()).toBeNull();
  await page.getByLabel("Grid capacity").fill("100");
  await click("Validate");
  await expect(page.getByRole("dialog")).toContainText("grid_kw: short");
  await page.getByTitle("Close").click();
  await page.getByLabel("Grid capacity").fill("100000");
  await page.getByLabel("Hardware").selectOption("modular");
  await page.getByLabel("Budget").fill("800000000");
  await click("Optimize");
  await expect(page.locator(".design")).toHaveCount(2);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(600);
  await page.screenshot({ path: "test-results/mobile.png" });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  expect(errors).toEqual([]);
});
