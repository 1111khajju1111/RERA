import { test, expect } from "@playwright/test";

test("India-wide workflow: no-rules state stays honest, evaluation runs on real predictions", async ({ page }) => {
  const email = `wf_${Date.now()}_${Math.random().toString(36).slice(2, 6)}@example.com`;
  await page.goto("/register");
  await page.getByPlaceholder("Er. Aarav Mehta").fill("Workflow Tester");
  await page.getByPlaceholder("aarav@engineering.in").fill(email);
  await page.getByPlaceholder("••••••••").fill("SecurePass123!");
  await page.getByRole("button", { name: "Register & Enter" }).click();
  await expect(page).toHaveURL("/");

  // Step 1: create a project in a State that has no rules yet
  await page.goto("/projects");
  await page.getByRole("button", { name: "New project" }).first().click();
  await page.getByLabel("Project name").fill("Chennai Row Houses");
  await page.getByTestId("state-selector").click();
  await page.getByPlaceholder("Search a state, UT or city").fill("Tamil");
  await page.locator("li[role=option]", { hasText: "Tamil Nadu" }).click();
  await expect(page.getByTestId("coverage-note")).toContainText("Rules not yet verified for this jurisdiction. Manual regulatory review is required.");
  await page.getByTestId("city-selector").selectOption("Chennai");
  await page.getByTestId("project-create-form").getByRole("button", { name: "Create project" }).click();
  await page.waitForURL(/\/projects\/.+/);
  await expect(page.getByTestId("workflow-stepper")).toBeVisible();
  await expect(page.getByText("Chennai, Tamil Nadu", { exact: false })).toBeVisible();

  // Step 2-5: load the sample drawing and run the check; no Maharashtra rule may leak in
  await page.goto("/drawings");
  await page.getByTestId("drawing-file-input").setInputFiles(require("path").resolve(__dirname, "../../sample-data/sample_noncompliant_residence.dxf"));
  await expect(page.getByText("sample_noncompliant_residence.dxf").first()).toBeVisible({ timeout: 30_000 });
  await page.goto("/compliance");
  await page.getByRole("button", { name: /Run Compliance Audit/ }).first().click();
  await expect(page.getByText("RERA-SEC4-AREA-01").first()).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("UDCPR-CORR-01")).toHaveCount(0);
  await expect(page.locator('[data-status="NOT DETECTED"]').first()).toBeVisible();

  // Coverage table lists all 36 States and UTs
  await page.goto("/regulations");
  await page.getByTestId("tab-coverage").click();
  await expect(page.getByTestId("coverage-table").locator("tbody tr")).toHaveCount(36);

  // Evaluation: live CAD benchmark produces computed metrics and a confusion matrix
  await page.goto("/evaluation");
  await page.getByTestId("install-samples").click();
  await page.getByTestId("evaluate-cad_extraction").click();
  await page.getByTestId("run-evaluation").click();
  await expect(page.getByTestId("eval-result")).toContainText("RERA Auditor DXF parser", { timeout: 30_000 });
  await page.getByRole("tab", { name: /Room type recognition/ }).click();
  await expect(page.getByTestId("confusion-matrix")).toBeVisible();
  await expect(page.getByTestId("eval-history")).toContainText("predicted now");
});
