import { test, expect, type Page } from "@playwright/test";
import path from "path";

const SAMPLE_DXF = path.resolve(__dirname, "../../sample-data/sample_noncompliant_residence.dxf");

const capture = process.env.CAPTURE_SCREENSHOTS === "1";
const shot = (n: string) => `../docs/screenshots/${n}.png`;

async function register(page: Page) {
  await page.goto("/register");
  await page.getByPlaceholder("Er. Aarav Mehta").fill("Asha Reviewer");
  await page.getByPlaceholder("aarav@engineering.in").fill(`rv_${Date.now()}_${Math.random().toString(36).slice(2, 6)}@example.com`);
  await page.getByPlaceholder("••••••••").fill("SecurePass123!");
  await page.getByRole("button", { name: "Register & Enter" }).click();
  await expect(page).toHaveURL("/");
}

test.setTimeout(90_000);

test("review an extracted measurement: correction is audited and rules re-run", async ({ page }, info) => {
  await register(page);
  await page.goto("/projects");
  await page.getByRole("button", { name: "New project" }).first().click();
  await page.getByLabel("Project name").fill("Guntur Review");
  await page.getByTestId("state-selector").click();
  await page.getByPlaceholder("Search a state, UT or city").fill("Andhra");
  await page.locator("li[role=option]", { hasText: "Andhra Pradesh" }).first().click();
  await page.getByTestId("city-selector").selectOption("Guntur");
  await page.getByLabel("How it will be used").selectOption("Individual residential");
  await page.getByTestId("project-create-form").getByRole("button", { name: "Create project" }).click();
  await page.waitForURL(/\/projects\/.+/);
  await page.goto("/drawings");
  await page.getByTestId("drawing-file-input").setInputFiles(SAMPLE_DXF);
  await expect(page.getByText("sample_noncompliant_residence.dxf").first()).toBeVisible({ timeout: 30_000 });
  await page.goto("/compliance");
  await page.getByRole("button", { name: /Run Compliance Audit/ }).first().click();
  await expect(page.getByText("AP-CORR-01").first()).toBeVisible({ timeout: 20_000 });
  await page.goto("/drawings");

  const panel = page.getByTestId("expert-review-panel");
  await expect(panel).toBeVisible({ timeout: 20_000 });
  const row = panel.locator('tr[data-param="corridor_width_m"]');
  await expect(row).toBeVisible();
  await expect(panel.locator('tr[data-param="front_setback_m"] [data-basis="inferred"]')).toHaveCount(1);
  await row.getByRole("button", { name: "Correct corridor_width_m" }).click();
  await row.getByLabel("Correct value for corridor_width_m").fill("1.1");
  await row.getByLabel("Review note").fill("measured on sheet A-101");
  await row.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("AP-CORR-01: FAIL → PASS").first()).toBeVisible({ timeout: 20_000 });
  await expect(panel.getByTestId("review-trail")).toContainText("corridor_width_m");
  await expect(panel.getByTestId("review-trail")).toContainText("Asha Reviewer");
  if (capture && info.project.name === "desktop-chromium") {
    await panel.scrollIntoViewIfNeeded();
    await panel.screenshot({ path: shot("21_expert_review") });
  }
});

test("coverage matrix lists every State and UT layer by layer", async ({ page }, info) => {
  await register(page);
  await page.goto("/regulations");
  const table = page.getByTestId("coverage-table");
  await page.getByTestId("tab-coverage").click();
  await expect(table.locator("tbody tr")).toHaveCount(36);
  const ap = table.locator("tbody tr", { hasText: "Andhra Pradesh" });
  await expect(ap.getByRole("link", { name: "rera.ap.gov.in" })).toBeVisible();
  const ts = table.locator("tbody tr", { hasText: "Telangana" });
  await expect(ts.locator('[data-layer="state_building"]')).toContainText("Source listed, not verified");
  await expect(table.locator("tbody tr", { hasText: "Tamil Nadu" })).toContainText("Rules not yet verified for this jurisdiction");
  if (capture && info.project.name === "desktop-chromium") {
    await page.setViewportSize({ width: 1600, height: 1000 });
    await table.scrollIntoViewIfNeeded();
    await page.screenshot({ path: shot("22_coverage_matrix") });
  }
});
