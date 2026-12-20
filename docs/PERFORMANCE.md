# Animation and interaction performance (measured)

Measured on 2026-12-12 with `PERF=1 npx playwright test tests/performance.spec.ts` against the production
build (`next build` + `next start`). Raw numbers: `docs/performance/results-*.json`.

**Method.** During each interaction the page records every `requestAnimationFrame` timestamp and every long task
(main thread blocked > 50 ms, `PerformanceObserver`). We report the median frame rate, the 95th-percentile frame time,
the share of frames slower than 25 ms (1.5 × a 60 Hz frame), and the long-task count.

**Machine.** Headless Chromium on a 2-core cloud container **without a GPU**, so WebGL runs in software. Treat these as a
pessimistic lower bound; a laptop with a GPU will do better, especially in 3D. Desktop viewport 1280×720; mobile is the
Pixel 5 profile (393×851, touch).

| Interaction | Desktop fps (median) | Desktop p95 frame ms | Desktop frames > 25 ms | Mobile fps | Mobile p95 ms | Mobile frames > 25 ms | Long tasks (desktop / mobile) |
|---|---|---|---|---|---|---|---|
| idle dashboard (baseline) | 60 | 16.8 | 0 % | 60 | 16.8 | 0 % | 0 / 0 |
| page transition: dashboard → projects (client-side link) | 60 | 16.8 | 0 % | 60 | 16.8 | 1 % | 0 / 2 |
| modal open/close: new project | 60 | 16.8 | 0 % | 60 | 16.7 | 0 % | 0 / 0 |
| loading indicators: run compliance audit | 60 | 33.3 | 5.6 % | 60 | 16.8 | 0 % | 0 / 0 |
| 2D viewer: pan and zoom | 60 | 16.8 | 0 % | 60 | 16.8 | 0 % | 0 / 0 |
| 3D viewer: camera orbit | 30 | 50 | 85.5 % | 30 | 33.4 | 51.2 % | 1 / 0 |
| dashboard charts: install samples and render | 60 | 16.8 | 0 % | 60 | 16.7 | 0 % | 0 / 0 |

## Reading the results

- Page transitions, modal animations, loading indicators, chart rendering and 2D pan/zoom hold **60 fps** at the
  median on both viewports, with at most a few slow frames while data loads.
- The **3D viewer** runs at **30 fps** with software rendering. Before this round it ran at 20 fps on the mobile profile
  with 14 long tasks; capping the pixel ratio at 1.5 and lowering resolution during camera movement (drei
  `AdaptiveDpr`) raised it to 30 fps with no long tasks. The desktop figure did not change: it is limited by the
  software renderer. We do **not** claim 60 fps for 3D on this hardware.
- No interaction outside the 3D viewer produced long tasks on desktop; mobile shows two short ones during the client-side
  navigation (route code loading).

## Reduced motion

`tests/performance.spec.ts` also checks, with `prefers-reduced-motion: reduce`, that CSS transitions and animations
collapse to ≈ 0 ms (passed). Framer Motion animations now follow the same setting through
`<MotionConfig reducedMotion="user">` in `components/Providers.tsx`; before this round only CSS animations did.

## Re-running

```bash
cd frontend && npm run build && npm start &          # and the backend on :8000
PERF=1 npx playwright test tests/performance.spec.ts   # PW_CHROME_PATH=... to use a system Chrome
```
