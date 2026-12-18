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

test("source-backed server selection and pricing", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  await page.setViewportSize({ width: 1440, height: 940 });
  await page.goto("/");
  await expect(page.locator(".design")).toHaveCount(4);
  await page.getByTitle("Catalog").click();
  const dialog = page.getByRole("dialog");
  const apply = dialog.getByRole("button", { name: "Apply & optimize" });
  await expect(apply).toBeDisabled();
  await expect(dialog.getByText("14,300")).toBeVisible();
  await dialog.getByLabel("B200 rack price").fill("1600000");
  await dialog.getByLabel("Servers per rack").fill("3");
  await expect(apply).toBeDisabled();
  await dialog.getByLabel("Servers per rack").fill("4");
  await dialog.getByLabel("H200 rack price").fill("1200000");
  await dialog.getByLabel("B200 rack price").fill("1600000");
  await page.screenshot({ path: "test-results/catalog.png" });
  await apply.click();
  await expect(page.locator(".active")).toContainText("dgx-h200-625");
  await expect(page.getByRole("combobox", { name: "Cooling" })).toHaveValue(
    "air",
  );
  await page.getByLabel("Min memory").fill("175");
  await page.getByRole("button", { name: "Optimize", exact: true }).click();
  await expect(page.locator(".active")).toContainText("dgx-b200-625");
  await page.getByRole("button", { name: "Validate", exact: true }).click();
  await expect(dialog).toContainText("gpu_memory_gb: short by 34");
  await page.getByTitle("Close").click();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByTitle("Catalog").click();
  await expect(dialog.getByLabel("H200 rack price")).toHaveValue("1200000");
  await page.screenshot({ path: "test-results/catalog-mobile.png" });
  expect(errors).toEqual([]);
});

test("benchmark costs and reconciliation", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.setViewportSize({ width: 1440, height: 950 });
  await page.goto("/");
  await expect(page.locator(".design")).toHaveCount(4);
  await page.getByTitle("Projects", { exact: true }).click();
  await page.getByRole("button", { name: "texas", exact: true }).click();
  await expect(page.getByText("US benchmark · 2026")).toBeVisible({
    timeout: 15000,
  });
  await page.getByTitle("Financial").click();
  await expect(page.getByRole("dialog")).toContainText("$14–16");
  await page.screenshot({ path: "test-results/benchmark.png" });
  await page.getByTitle("Close").click();
  await page.getByRole("button", { name: "Validate", exact: true }).click();
  await expect(page.getByRole("dialog")).toContainText(
    "36/36 baseline calculation checks passed",
  );
  await page.getByTitle("Close").click();
  await page.getByLabel("Select equipment").selectOption("ups-01");
  await expect(page.getByText("Eaton Power Xpert 9395P")).toBeVisible();
  expect(errors).toEqual([]);
});
test("delivery constraints and fabric degradation", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1060 });
  await page.goto("/");
  const click = async (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await expect(page.locator(".design")).toHaveCount(4);
  await click("Projects");
  await click("delivery");
  await expect(page.locator(".active")).toContainText("dgx-h100");
  await click("Simulate");
  await click("Run failure");
  await expect(page.locator(".warning")).toContainText("32 servers lose one");
  await click("Clear");
  await click("Engineering");
  const panel = page.getByRole("dialog");
  await expect(panel).toContainText("Ready 2027-08-18");
  await expect(panel).toContainText("0.350 of");
  await page.screenshot({ path: "test-results/delivery.png" });
  await page
    .getByLabel("Activity", { exact: true })
    .selectOption("Utility connection");
  await page.getByLabel("Fixed days").fill("180");
  await click("Re-optimize");
  await expect(panel).toContainText("Ready 2027-09-02");
  await page
    .getByLabel("Activity", { exact: true })
    .selectOption("Utility connection");
  await page.getByLabel("Fixed days").fill("209");
  await click("Re-optimize");
  await expect(panel).toContainText("deadline_days: short by 1");
});
test("phased service and acceptance", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1060 });
  await page.goto("/");
  const click = async (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await expect(page.locator(".design")).toHaveCount(4);
  await click("Projects");
  await click("phased");
  await expect(
    page.getByText("Baseline sustained service · 2027-09-04"),
  ).toBeVisible();
  await click("Engineering");
  const panel = page.locator(".handover");
  await expect(panel).toContainText("3 blocks · 992 GPUs");
  await expect(panel).toContainText("Grid short 50.42 kW");
  await click("Stage leaves");
  await expect(panel).toContainText("4 blocks · 1,024 GPUs");
  await expect(panel).toContainText("64 switches");
  await page.screenshot({ path: "test-results/phased.png" });
  await page.getByLabel("Inspect date").fill("2027-07-12");
  await expect(panel).toContainText("32 racks in acceptance");
  await click("Both changes");
  await expect(panel).toContainText("4 blocks · 1,024 GPUs");
  await panel.getByText("Rack milestones").click();
  await expect(panel).toContainText("2027-08-18");
  await page.getByLabel("Reserve kW").fill("19");
  await click("Replay scenarios");
  await expect(panel.locator("tbody tr").nth(1)).toContainText("2027-09-04");
  await click("Stage leaves");
  await expect(panel).toContainText("Grid short 0.78 kW");
});
