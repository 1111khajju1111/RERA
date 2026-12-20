import { test, expect, type Page } from "@playwright/test";

const shot = (name: string) => `../docs/screenshots/${name}.png`;
const capture = process.env.CAPTURE_SCREENSHOTS === "1";

async function register(page: Page, email: string) {
  await page.goto("/register");
  await page.getByPlaceholder("Er. Aarav Mehta").fill("Studio Tester");
  await page.getByPlaceholder("aarav@engineering.in").fill(email);
  await page.getByPlaceholder("••••••••").fill("SecurePass123!");
  await page.getByRole("button", { name: "Register & Enter" }).click();
  await expect(page).toHaveURL("/");
}

test.setTimeout(90_000);

test("Andhra Pradesh audit shows rule-by-rule reasoning", async ({ page }, info) => {
  await register(page, `ap_${Date.now()}_${Math.random().toString(36).slice(2, 6)}@example.com`);
  await page.goto("/projects");
  await page.getByRole("button", { name: "New project" }).first().click();
  await page.getByLabel("Project name").fill("Guntur Residence");
  await page.getByTestId("state-selector").click();
  await page.getByPlaceholder("Search a state, UT or city").fill("Andhra");
  await page.locator("li[role=option]", { hasText: "Andhra Pradesh" }).first().click();
  await page.getByTestId("city-selector").selectOption("Guntur");
  await page.getByLabel("How it will be used").selectOption("Individual residential");
  await page.getByTestId("project-create-form").getByRole("button", { name: "Create project" }).click();
  await page.waitForURL(/\/projects\/.+/);

  await page.goto("/drawings");
  await page.getByTestId("drawing-file-input").setInputFiles(require("path").resolve(__dirname, "../../sample-data/sample_noncompliant_residence.dxf"));
  await expect(page.getByText("sample_noncompliant_residence.dxf").first()).toBeVisible({ timeout: 30_000 });
  await page.getByLabel("Which value to supply").selectOption("building_height_m");
  await page.getByLabel("Value to supply", { exact: true }).fill("6.5");
  await page.getByRole("button", { name: "Save Parameter" }).click();
  await page.getByLabel("Which value to supply").selectOption("dwelling_unit_area_sqm");
  await page.getByLabel("Value to supply", { exact: true }).fill("140");
  await page.getByRole("button", { name: "Save Parameter" }).click();

  await page.goto("/compliance");
  await page.getByRole("button", { name: /Run Compliance Audit/ }).first().click();
  await expect(page.getByText("AP-CORR-01").first()).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("UDCPR-CORR-01")).toHaveCount(0);

  const why = page.getByRole("button", { name: "Why this result?" }).first();
  await why.click();
  await expect(page.getByTestId("decision-trace").first()).toBeVisible();
  if (capture && info.project.name === "desktop-chromium") {
    await page.getByTestId("decision-trace").first().evaluate((el) => el.scrollIntoView({ block: "center" }));
    await page.screenshot({ path: shot("19_ap_audit_trace"), fullPage: false });
  }
});

test("Rule Studio: regulation text becomes a reviewed, testable rule", async ({ page }, info) => {
  // ADMIN_EMAILS on the e2e backend must include this pattern's address; a non-admin still sees review tools.
  await register(page, `studio_${Date.now()}_${Math.random().toString(36).slice(2, 6)}@example.com`);
  await page.goto("/rule-studio");
  await expect(page.getByRole("heading", { name: "Rule Studio" })).toBeVisible();
  await page.getByTestId("studio-text").fill(
    "In educational buildings the corridor shall not be less than 1.50 m wide. The riser of a staircase shall not exceed 17.5 cm.",
  );
  await page.getByPlaceholder("Source document").fill("Andhra Pradesh Building Rules, 2017");
  await page.getByPlaceholder("Clause / table").fill("Table-9");
  await page.getByTestId("studio-extract").click();
  const editor = page.getByTestId("draft-editor");
  await expect(editor).toBeVisible({ timeout: 15_000 });
  await expect(editor.getByText("Requires (all must hold)")).toBeVisible();

  // Try the rule with a narrow corridor -> FAIL with a trace
  const inputs = editor.getByPlaceholder("value");
  await inputs.first().fill("1.2");
  if (await editor.getByText("occupancy type").count()) {
    await editor.locator("label", { hasText: "occupancy type" }).locator("select").selectOption("Educational");
  }
  await editor.getByRole("button", { name: "Run test" }).click();
  await expect(editor.locator("[data-status]").first()).toBeVisible();
  await editor.getByRole("button", { name: "Why this result?" }).click();
  await expect(editor.getByTestId("decision-trace")).toBeVisible();
  await expect(editor.getByText("Only an administrator can approve rules")).toBeVisible();

  if (capture && info.project.name === "desktop-chromium") {
    await page.screenshot({ path: shot("20_rule_studio"), fullPage: true });
  }

  await editor.getByRole("button", { name: "Reject" }).click();
  await expect(page.getByText("Rejected").first()).toBeVisible();
});
