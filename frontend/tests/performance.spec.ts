import { test, expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

/**
 * Measures animation smoothness instead of claiming it.
 *
 * For each interaction we sample real frame times with requestAnimationFrame and count long tasks
 * (> 50 ms main-thread blocks) with PerformanceObserver. Results are written to
 * docs/performance/results-<project>.json. Run with:  PERF=1 npx playwright test tests/performance.spec.ts
 *
 * Numbers depend on the machine: headless Chromium without a GPU renders in software, so these are a
 * pessimistic lower bound for a normal laptop.
 */
test.skip(!process.env.PERF, "Set PERF=1 to run the performance measurement");
test.setTimeout(300_000);

interface Sample { name: string; frames: number; fps_median: number; frame_ms_p95: number; frame_ms_max: number; dropped_pct: number; long_tasks: number; long_task_ms: number }

async function startSampling(page: Page) {
  await page.evaluate(() => {
    const w = window as unknown as { __perf: { t: number[]; lt: number[]; on: boolean; id: number } };
    const id = Math.random();
    w.__perf = { t: [], lt: [], on: true, id };
    try {
      new PerformanceObserver((list) => { for (const e of list.getEntries()) w.__perf.lt.push(e.duration); }).observe({ type: "longtask", buffered: false });
    } catch { /* longtask not supported */ }
    // each run has its own token, so a loop left over from an earlier run stops instead of adding frames
    const tick = (ts: number) => { if (!w.__perf.on || w.__perf.id !== id) return; w.__perf.t.push(ts); requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  });
}

async function stopSampling(page: Page, name: string): Promise<Sample> {
  const raw = await page.evaluate(() => {
    const w = window as unknown as { __perf?: { t: number[]; lt: number[]; on: boolean } };
    if (!w.__perf) return { t: [] as number[], lt: [] as number[] };  // a full page load reset the sampler
    w.__perf.on = false;
    return { t: w.__perf.t, lt: w.__perf.lt };
  });
  const d = raw.t.slice(1).map((x, i) => x - raw.t[i]).sort((a, b) => a - b);
  const q = (p: number) => (d.length ? d[Math.min(d.length - 1, Math.floor(p * d.length))] : 0);
  const median = q(0.5);
  return {
    name, frames: d.length, fps_median: median ? Math.round(1000 / median) : 0,
    frame_ms_p95: Math.round(q(0.95) * 10) / 10, frame_ms_max: Math.round((d[d.length - 1] || 0) * 10) / 10,
    dropped_pct: d.length ? Math.round((d.filter((x) => x > 1000 / 60 * 1.5).length / d.length) * 1000) / 10 : 0,
    long_tasks: raw.lt.length, long_task_ms: Math.round(raw.lt.reduce((a, b) => a + b, 0)),
  };
}

async function measure(page: Page, name: string, action: () => Promise<void>, settleMs = 600): Promise<Sample> {
  await startSampling(page);
  await action();
  await page.waitForTimeout(settleMs);
  return stopSampling(page, name);
}

test("measure animation and interaction performance", async ({ page }, info) => {
  const results: Sample[] = [];
  const email = `perf_${Date.now()}_${Math.random().toString(36).slice(2, 6)}@example.com`;
  await page.goto("/register");
  await page.getByPlaceholder("Er. Aarav Mehta").fill("Perf Tester");
  await page.getByPlaceholder("aarav@engineering.in").fill(email);
  await page.getByPlaceholder("••••••••").fill("SecurePass123!");
  await page.getByRole("button", { name: "Register & Enter" }).click();
  await expect(page).toHaveURL("/");
  await page.waitForTimeout(800);

  results.push(await measure(page, "idle dashboard (baseline)", async () => { await page.waitForTimeout(1500); }, 0));
  results.push(await measure(page, "page transition: dashboard → projects (client-side link)", async () => {
    if (!(await page.locator('a[href="/projects"]').first().isVisible())) {
      await page.getByRole("button", { name: "Open navigation menu" }).click();
    }
    await page.locator('a[href="/projects"]:visible').first().click();
    await page.getByRole("button", { name: "New project" }).first().waitFor();
  }));
  results.push(await measure(page, "modal open/close: new project", async () => {
    await page.getByRole("button", { name: "New project" }).first().click();
    await page.getByLabel("Project name").waitFor();
    await page.keyboard.press("Escape");
  }));

  await page.goto("/drawings");
  await page.getByTestId("drawing-file-input").setInputFiles(path.resolve(__dirname, "../../sample-data/sample_noncompliant_residence.dxf"));
  await page.getByText("sample_noncompliant_residence.dxf").first().waitFor({ timeout: 30_000 });
  results.push(await measure(page, "loading indicators: run compliance audit", async () => {
    await page.goto("/compliance");
    await page.getByRole("button", { name: /Run Compliance Audit/ }).first().click();
    await page.locator("[data-status]").first().waitFor({ timeout: 30_000 });
  }));

  await page.goto("/viewer-2d");
  await page.getByText("2D CAD Vector Plan").waitFor();
  const svg = page.locator("svg").filter({ has: page.locator("path, polyline, line, polygon") }).last();
  const box = await svg.boundingBox();
  if (box) {
    results.push(await measure(page, "2D viewer: pan and zoom", async () => {
      const cx = box.x + box.width / 2, cy = box.y + box.height / 2;
      await page.mouse.move(cx, cy);
      await page.mouse.down();
      for (let i = 0; i < 30; i++) await page.mouse.move(cx + i * 6, cy + i * 3);
      await page.mouse.up();
      for (let i = 0; i < 6; i++) await page.mouse.wheel(0, -120);
    }));
  }

  await page.goto("/viewer-3d");
  const canvas = page.locator("canvas").first();
  await canvas.waitFor({ timeout: 30_000 });
  await page.waitForTimeout(1500);
  const cb = await canvas.boundingBox();
  if (cb) {
    results.push(await measure(page, "3D viewer: camera orbit", async () => {
      const cx = cb.x + cb.width / 2, cy = cb.y + cb.height / 2;
      await page.mouse.move(cx, cy);
      await page.mouse.down();
      for (let i = 0; i < 40; i++) await page.mouse.move(cx + i * 8, cy + Math.sin(i / 5) * 40);
      await page.mouse.up();
    }, 1000));
  }

  await page.goto("/evaluation");
  results.push(await measure(page, "dashboard charts: install samples and render", async () => {
    await page.getByTestId("install-samples").click();
    await page.getByTestId("evaluate-cad_extraction").waitFor({ timeout: 20_000 });
  }));

  const outDir = path.resolve(__dirname, "../../docs/performance");
  fs.mkdirSync(outDir, { recursive: true });
  const payload = {
    measured_at: new Date().toISOString(), project: info.project.name, viewport: page.viewportSize(),
    browser: `${info.project.use.browserName ?? "chromium"} (headless)`,
    note: "rAF frame sampling + PerformanceObserver longtask. Headless, software rendering, no GPU: a pessimistic lower bound.",
    results,
  };
  fs.writeFileSync(path.join(outDir, `results-${info.project.name}.json`), JSON.stringify(payload, null, 2));
  for (const r of results) expect(r.frames).toBeGreaterThan(0);
});

test("reduced-motion preference disables decorative animation", async ({ browser }) => {
  const ctx = await browser.newContext({ reducedMotion: "reduce" });
  const page = await ctx.newPage();
  await page.goto("/login");
  const t = await page.evaluate(() => {
    const el = document.createElement("div");
    el.style.transition = "opacity 400ms ease";
    el.style.animation = "spin 2s linear infinite";
    document.body.appendChild(el);
    const cs = getComputedStyle(el);
    return { transition: cs.transitionDuration, animation: cs.animationDuration, matches: matchMedia("(prefers-reduced-motion: reduce)").matches };
  });
  expect(t.matches).toBe(true);
  expect(parseFloat(t.transition)).toBeLessThan(0.01);
  expect(parseFloat(t.animation)).toBeLessThan(0.01);
  await ctx.close();
});
