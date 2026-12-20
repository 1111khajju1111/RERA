import { test, expect, type Page } from "@playwright/test";

/** Screenshots of the features added in the final enhancement. CAPTURE_SCREENSHOTS=1, desktop only. */
test.skip(process.env.CAPTURE_SCREENSHOTS !== "1", "Set CAPTURE_SCREENSHOTS=1");
test.setTimeout(120_000);
const shot = (n: string) => `../docs/screenshots/${n}.png`;

async function register(page: Page) {
  await page.goto("/register");
  await page.getByPlaceholder("Er. Aarav Mehta").fill("Asha Reviewer");
  await page.getByPlaceholder("aarav@engineering.in").fill(`sc_${Date.now()}_${Math.random().toString(36).slice(2, 6)}@example.com`);
  await page.getByPlaceholder("••••••••").fill("SecurePass123!");
  await page.getByRole("button", { name: "Register & Enter" }).click();
  await expect(page).toHaveURL("/");
}

test("final enhancement screenshots", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop-chromium");
  await page.setViewportSize({ width: 1440, height: 1000 });
  await register(page);

  // selector coverage note for a State without rules
  await page.goto("/projects");
  await page.getByRole("button", { name: "New project" }).first().click();
  await page.getByLabel("Project name").fill("Pune Plot");
  await page.getByTestId("state-selector").click();
  await page.getByPlaceholder("Search a state, UT or city").fill("Tamil");
  await page.locator("li[role=option]", { hasText: "Tamil Nadu" }).click();
  await expect(page.getByTestId("coverage-note")).toContainText("Rules not yet verified for this jurisdiction");
  await page.screenshot({ path: shot("07_selector_chosen") });
  await page.keyboard.press("Escape");

  // Maharashtra project: context-dependent threshold awaiting confirmation
  await page.goto("/projects");
  await page.getByRole("button", { name: "New project" }).first().click();
  await page.getByLabel("Project name").fill("Pune Residence");
  await page.getByTestId("state-selector").click();
  await page.getByPlaceholder("Search a state, UT or city").fill("Maharashtra");
  await page.locator("li[role=option]", { hasText: "Maharashtra" }).first().click();
  await page.getByTestId("city-selector").selectOption({ index: 1 });
  await page.getByTestId("project-create-form").getByRole("button", { name: "Create project" }).click();
  await page.waitForURL(/\/projects\/.+/);
  await page.goto("/drawings");
  await page.getByTestId("drawing-file-input").setInputFiles(require("path").resolve(__dirname, "../../sample-data/sample_noncompliant_residence.dxf"));
  await expect(page.getByText("sample_noncompliant_residence.dxf").first()).toBeVisible({ timeout: 30_000 });
  await page.goto("/compliance");
  await page.getByRole("button", { name: /Run Compliance Audit/ }).first().click();
  const btn = page.getByTestId("confirm-threshold-UDCPR-COV-01");
  await expect(btn).toBeVisible({ timeout: 20_000 });
  const card = page.locator("[data-status]", { has: btn }).first();
  await btn.scrollIntoViewIfNeeded();
  await page.getByText("Why this result?").nth(0).waitFor();
  await page.screenshot({ path: shot("23_threshold_confirmation") });

  // evaluation run with held-out labelling
  await page.goto("/evaluation");
  await page.getByTestId("install-samples").click();
  await page.getByTestId("evaluate-cad_extraction").click();
  await page.getByTestId("run-evaluation").click();
  await expect(page.getByTestId("eval-result")).toContainText("Result type", { timeout: 30_000 });
  await page.getByTestId("eval-result").scrollIntoViewIfNeeded();
  await page.screenshot({ path: shot("24_eval_held_out_label") });
  void card;
});
