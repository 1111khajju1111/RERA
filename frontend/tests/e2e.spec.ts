import { test, expect } from "@playwright/test";
import path from "path";

const SAMPLE_DXF = path.resolve(__dirname, "../../sample-data/sample_noncompliant_residence.dxf");
import zlib from "zlib";

function createValidPngBuffer(): Buffer {
  const crcTable = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    crcTable[n] = c >>> 0;
  }
  const crc32 = (buf: Buffer) => {
    let c = 0xffffffff;
    for (let i = 0; i < buf.length; i++) c = crcTable[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  };
  const chunk = (type: string, data: Buffer) => {
    const len = Buffer.alloc(4);
    len.writeUInt32BE(data.length, 0);
    const typeBuf = Buffer.from(type, "ascii");
    const crcBuf = Buffer.alloc(4);
    crcBuf.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
    return Buffer.concat([len, typeBuf, data, crcBuf]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(2, 0);
  ihdr.writeUInt32BE(2, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // RGB
  const raw = Buffer.from([0, 53, 106, 230, 53, 106, 230, 0, 66, 198, 217, 66, 198, 217]);
  const idat = zlib.deflateSync(raw);
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk("IHDR", ihdr),
    chunk("IDAT", idat),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

test("complete UI/UX, navigation, avatar upload/remove, CAD/3D, toggles, and GIS workflow", async ({
  page,
  isMobile,
}) => {
  const email = `e2e_${Date.now()}_${Math.random().toString(36).slice(2, 6)}@example.com`;

  await page.goto("/register");
  await page.getByPlaceholder("Er. Aarav Mehta").fill("E2E Architect");
  await page.getByPlaceholder("aarav@engineering.in").fill(email);
  await page.getByPlaceholder("••••••••").fill("SecurePass123!");
  await page.getByRole("button", { name: "Register & Enter" }).click();

  await expect(page).toHaveURL("/");
  await expect(page.getByText(/Welcome back/i)).toBeVisible();

  // Theme switching
  const themeBtn = page.getByTestId("theme-toggle");
  await themeBtn.click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await themeBtn.click();
  await expect(page.locator("html")).not.toHaveClass(/dark/);

  // Desktop Sidebar expand & collapse
  if (!isMobile) {
    await page.getByTestId("sidebar-toggle").click(); // collapse
    await page.getByTestId("sidebar-toggle").click(); // expand again
    await expect(page.getByRole("link", { name: "GIS Site Intelligence" }).first()).toBeVisible();
  }

  // Create a project and upload the sample DXF on the Drawings page
  await page.getByTestId("new-project-btn").click();
  await page.getByLabel("Project name").fill("E2E Residence");
  await page.getByTestId("state-selector").click();
  await page.getByPlaceholder("Search a state, UT or city").fill("Maharashtra");
  await page.locator("li[role=option]", { hasText: "Maharashtra" }).first().click();
  await page.getByTestId("project-create-form").getByRole("button", { name: "Create project" }).click();
  await page.waitForURL(/\/projects\/.+/, { timeout: 25_000 });
  await page.goto("/drawings");
  await page.getByTestId("drawing-file-input").setInputFiles(SAMPLE_DXF);
  await expect(page.getByText("sample_noncompliant_residence.dxf").first()).toBeVisible({ timeout: 30_000 });

  // Run the audit, then toggle Rule Engine OFF and back ON (controls live on the Compliance page)
  await page.goto("/compliance");
  await page.getByTestId("run-compliance-btn").click();
  await page.locator("[data-status]").first().waitFor({ timeout: 30_000 });
  await page.getByTestId("toggle-rule-engine").click();
  await expect(
    page.getByText("Compliance Rule Engine is disabled.", { exact: true })
  ).toBeVisible();
  await page.getByTestId("toggle-rule-engine").click();

  // Navigate to dedicated 2D Viewer & 3D Explorer routes
  await page.goto("/viewer-2d");
  await expect(page.getByText("2D CAD Vector Plan")).toBeVisible();

  await page.goto("/viewer-3d");
  await expect(page.locator("canvas")).toBeVisible();

  // Navigate to Compliance Audit & check statutory separation
  await page.goto("/compliance");
  await expect(
    page.getByText(/Physical Building-Code & Development-Control Checks/i)
  ).toBeVisible();
  await expect(
    page.getByText(/RERA Act, 2016 Statutory Obligations/i)
  ).toBeVisible();

  // Navigate to GIS Site Intelligence & verify MapLibre container + locate
  await page.goto("/gis");
  await expect(page.getByTestId("gis-map-container")).toBeVisible();
  await expect(
    page.getByTestId("gis-map-container").locator("canvas")
  ).toBeVisible();
  await page.getByTestId("gis-locate-btn").click();
  await expect(
    page.getByText(/Site Intelligence & Planning Authority Checklist/i)
  ).toBeVisible({ timeout: 20_000 });

  // Search a different address (verifies search_by_address overrides default coords)
  await page.getByPlaceholder("Search site address or locality...").fill("Mumbai, Maharashtra");
  await page.getByTestId("gis-search-btn").click();
  await expect(page.getByText(/Lat:\s*19\./)).toBeVisible({ timeout: 15_000 });

  // Navigate to Profile & test real PNG upload + preview + removal
  await page.goto("/profile");
  const pngBuffer = createValidPngBuffer();
  await page.getByTestId("avatar-file-input").setInputFiles({
    name: "avatar.png",
    mimeType: "image/png",
    buffer: pngBuffer,
  });
  await page.getByTestId("save-avatar-btn").click();
  await expect(page.getByText("Profile picture updated")).toBeVisible();

  await page.getByTestId("remove-avatar-btn").click();
  await page.getByTestId("confirm-remove-avatar-btn").click();
  await expect(page.getByText("Photo removed")).toBeVisible();

  // Check remaining routes load cleanly without 404/crash
  for (const route of [
    "/projects",
    "/drawings",
    "/regulations",
    "/assistant",
    "/corrections",
    "/analytics",
    "/reports",
    "/activity",
    "/settings",
  ]) {
    await page.goto(route);
    await expect(page.locator("body")).not.toContainText("This page could not be found");
  }
});
