# Test results

## Final enhancement (executed 2026-12-12, commit on branch `final-enhancement`)

Environment: Linux, 2 CPU cores, no GPU; Python 3.13; PostgreSQL 16 (no pgvector → JSONB fallback); Node 22;
Next.js 15 production build; Chromium (Playwright) headless.

| Suite | Command | Result |
|---|---|---|
| Backend | `cd backend && pytest -q` | **77 passed, 0 failed** |
| Frontend unit | `cd frontend && npx vitest run` | **7 passed** |
| Type check | `npx tsc --noEmit` | clean |
| Production build | `npx next build` | succeeded, 22 routes |
| End-to-end | `npx playwright test` (desktop + Pixel 5) | **10 passed, 2 failed (known, external), 6 skipped (opt-in)** |
| Performance | `PERF=1 npx playwright test tests/performance.spec.ts` | 4 passed; numbers in [PERFORMANCE.md](PERFORMANCE.md) |
| Research experiments | `python research/experiments/run_experiments.py` | E2 agreement 1.000 on 28 + 36 cases, 0.917 on 96 drawing cases, 0 unsafe PASS; E3 281 checks, 0 violations |
| Migrations | `alembic upgrade head` on an empty database; `upgrade → downgrade -1 → upgrade` on a populated one | clean |

### New backend test files (36 tests)

| File | Tests | Covers |
|---|---|---|
| `test_reviews.py` | 4 | extraction is never auto-verified and carries provenance; correction keeps the prediction, records reviewer and note, re-runs rules (AP-CORR-01 FAIL → PASS); rejection can never PASS; object review keeps the original prediction, legacy PATCH is audited; cross-user access refused; reviewed values export as a dataset and score (MAE 0.025) |
| `test_evaluation_integrity.py` | 4 | group splits keep each drawing in one split and are deterministic; row splits leak and the leak is reported; held-out flag; runs carry held-out status, honesty warnings, label verification; CSV export |
| `test_regulatory.py` | 4 | 36 jurisdictions; exact wording for uncovered places; 10-layer matrix; official RERA URLs are `.gov.in`; Telangana source listed, nothing encoded; context-dependent thresholds (unit + API, confirm requires a note, withdrawal reverts); rule source metadata |
| `test_ai_safety.py` | 9 | four adversarial answers (override, approval, invented law, false "compliant") never change results and are corrected or flagged; injection detected and fenced; grounded answer not flagged; detector units; time-out and failure give an honest unavailable state; no-key path |
| `test_reports_quality.py` | 3 | PDF sections incl. automated vs human-reviewed findings, evidence, unverified rules, expert reviews, report version; no over-claiming words in PDF, DOCX or XLSX; DOCX/XLSX structure |
| `test_ifc_and_gis.py` | 4 | IFC4 file in millimetres: units, space areas/widths, door width, unsupported `IfcRailing`; malformed IFC rejected; IFC upload drives the AP rules (corridor 0.95 m → FAIL); GIS responses labelled non-authoritative, State-specific RERA link, 400 on missing location |
| `test_rase.py` (updated) | — | Maharashtra unit set now 28 cases |

### Changes to original tests

- `test_api_and_compliance.py`: the fake Groq client now accepts `timeout`/`max_retries` keyword arguments, as the real
  client does (the service now sets a time-out).
- `test_engine_and_jurisdictions.py`: 8 bundled sample datasets (the AP case set was added); the live AP run must agree 36/36.
- Frontend `enhancements.test.tsx` and `workflow.spec.ts`: new coverage wording ("Rules not yet verified for this
  jurisdiction. Manual regulatory review is required.") and new badge labels.

### End-to-end detail

| Spec | Desktop | Mobile |
|---|---|---|
| `workflow.spec.ts` | passed | passed |
| `rule-studio.spec.ts` (2 tests) | passed | passed |
| `review.spec.ts` (2 tests, new): review a measurement → audit trail → rules re-run; coverage matrix | passed | passed |
| `e2e.spec.ts` (original) | failed at line 109 | failed at line 109 |
| `performance.spec.ts` (2 tests, `PERF=1` only) | passed when enabled | passed when enabled |
| `screenshots.spec.ts` (`CAPTURE_SCREENSHOTS=1`, desktop only) | passed when enabled | skipped |

The original spec still fails only at its address search, which needs the public OpenStreetMap geocoder; this
sandbox blocks `nominatim.openstreetmap.org`, map tiles, NASA EONET and USGS. Run it with internet access.

### Needs external services or credentials (not tested here)

- Live Groq answers (no key): the guard was tested with a stubbed model; the real model was not called.
- Map tiles, geocoding, OSM features, disaster feeds (network blocked); GIS logic was tested with stubs.
- pgvector (not installed on the test server).
- Real drawings and expert labels (none available); PDF/raster accuracy unmeasured.

---

# Earlier rounds

## First enhancement and RASE transformation (executed 2026-12-12)

Environment: Linux, Python 3.13, PostgreSQL 16 (pgvector not installed, so the JSONB fallback path was
exercised), Node 22, Next.js 15 production build, Chromium via Playwright. Second round (RASE transformation) re-run the same day.

## Baseline (original project, before any change)

- Backend `pytest`: **11 passed**
- Frontend `vitest`: **2 passed**
- `next build`: succeeded

## After the enhancement

### Backend: `cd backend && pytest -v` → **49 passed, 0 failed** (40 after the first enhancement)

| File | Tests | Covers |
|---|---|---|
| `test_api_and_compliance.py` | 6 | original suite: auth, ownership 403s, DXF upload, 3D scene, all 4 rule-engine/RAG toggle combinations, corrections accept/recheck/undo, chat, reports |
| `test_cad_parser.py` | 5 | original parser tests |
| `test_evaluation_metrics.py` | 11 | classification vs scikit-learn (binary and multiclass), zero-division → null, AUC with a single class, regression and units, R² undefined, detection IoU / P / R / mAP, polygon IoU / Dice, retrieval hand-computed, compliance false-pass counting, LLM automated vs human |
| `test_engine_and_jurisdictions.py` | 14 | unit conversion, boundaries, missing / low-confidence / conflict, applicability (NOT APPLICABLE / NEEDS REVIEW), evidence rules, 28 + 8 registry, coverage API, a Tamil Nadu project gets no Maharashtra rules, unverified-rules toggle, evaluation API end to end (upload, run, predictions join, compare, split, JSON/CSV/PDF export, cross-user 403, bad file 400), live evaluators on the bundled samples |
| `test_rase.py` | 9 | RASE semantics (Kleene AND/OR, selection, exceptions, unknowns, units), legacy rules converted to RASE, Andhra Pradesh end to end on a DXF (only AP + RERA rules applied), extraction metrics, Rule Studio extract → edit → test → reject, admin-only approval → new versioned rule, YAML export, live RASE evaluator, and the research suite: all 36 AP cases agree and all five safety properties have zero violations |
| `test_security.py` | 3 | fixed-window limiter, 429 on auth bursts, report generation cannot use another project's run |

One change to an original test: the front-setback rule now applies only to plots on 9–12 m roads, so the test
supplies `road_width_m = 10` before running the audit. Without it the rule correctly returns NEEDS REVIEW instead
of FAIL.

### Frontend unit: `npx vitest run` → **7 passed**

The 2 original tests, plus status-badge patterns and icons, coverage labels, "Not enough data" formatting, the
workflow stepper, and the location selector (search → choose → coverage note).

### Production build: `npx next build` → succeeded (23 routes, including `/evaluation` and `/rule-studio`)

### End-to-end: `PW_CHROME_PATH=<chromium or chrome> npx playwright test`

| Spec | Desktop | Mobile (Pixel 5) |
|---|---|---|
| `workflow.spec.ts` (new): create a Tamil Nadu project with the selector → coverage note → load drawing → run audit → only the RERA evidence rule, NOT DETECTED → 36-row coverage table → live CAD evaluation → confusion matrix → history | **passed** | **passed** |
| `rule-studio.spec.ts` (new): Guntur project, occupancy, supplied height and dwelling area → audit → AP-CORR-01 FAIL with "Why this result?" trace, no Maharashtra rules | **passed** | **passed** |
| `rule-studio.spec.ts` (new): paste two clauses → drafts → RASE editor → try it with a trace → non-admin sees no approve → reject | **passed** | **passed** |
| `e2e.spec.ts` (original) | failed at line 109 | failed at line 109 |

The original E2E fails at its GIS address search, which calls the public OpenStreetMap Nominatim geocoder.
This test environment blocks that host (also `tile.openstreetmap.org`, NASA EONET and USGS). To check everything
else, the same spec was run once with only the two geocoding steps removed (not committed): **passed on desktop
and mobile**. That covers registration, theme switching, sidebar, guided demo, rule-engine toggle, 2D viewer,
3D canvas, compliance separation, GIS map container, avatar upload/removal and all remaining routes. Run the full
spec on a machine with internet access to cover the geocoding step.

### Research experiments: `python research/experiments/run_experiments.py`

Ran without a database or network. Results in [research/results/RESULTS.md](../research/results/RESULTS.md):
E1 rule-based extraction, clause F1 0.944 (development split); E2 agreement 1.000 on 25 + 36 unit cases and 0.917
on 96 drawing cases, with 0 unsafe PASS; E3 275 property checks, 0 violations. The LLM rows were skipped (no key).

### Migrations

`alembic upgrade head` → `alembic downgrade -1` → `alembic upgrade head` ran cleanly on a database that already
held data, for both new migrations (`ca0e479308c4` jurisdictions + evaluation, `5b294a79bfbe` RASE rules and drafts).

### Not tested here

- With a real `GROQ_API_KEY` (no key in this environment): the assistant's "unavailable" path was exercised, not live LLM answers. The AI converter in Rule Studio and the LLM-as-judge baseline were therefore not run; they report "not available" instead of numbers.
- pgvector (extension not available on the test server): the JSONB vector fallback was used.
- IFC, PDF and raster parsing were not re-tested beyond the original suite.
