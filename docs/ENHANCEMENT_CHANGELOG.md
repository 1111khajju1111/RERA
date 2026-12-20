# Enhancement change log

This is an enhancement of the existing application; no part was rewritten from scratch. The original state
is the first git commit ("Baseline"); work is on the `enhancement` branch.

## Bugs and problems found and fixed

| Problem | Fix |
|---|---|
| Starter UDCPR / Karnataka rules were seeded as **VERIFIED** without a check of the official gazette. | Set to NEEDS REVIEW with a stated reason; existing databases are corrected on start-up unless a human reviewer owns the rule. |
| `RERA-SEC4-AREA-01` treated a disclosure duty as a measurement ("built-up area ≥ 1 sqm"). | Converted to a central document-evidence rule. |
| Report endpoint accepted any `run_id` (another user's run could be used). | Ownership check; returns 404. Test added. |
| Rate limiting was configured but never enforced (no middleware or decorators). | Enforced per-IP limiter: 120/min general, 10/min auth, configurable. Tests added. |
| Narrow rooms with off-centre labels lost their label (staircase → "wall"). | Two-pass label association; measured improvement. |
| 3D viewer blank without internet (CDN HDR map and CDN font). | Local lighting and a bundled font. |
| Admin regulation uploads defaulted to VERIFIED. | Default NEEDS REVIEW; reviewer and date recorded when set to VERIFIED. |

## Added

- India registry (28 States + 8 UTs), hierarchical rule selection, live coverage status, `/api/jurisdictions`.
- Engine v2: NOT APPLICABLE, applicability conditions, unit conversion, `<`, `>`, boolean and evidence rules,
  boundary tolerance, plain-language explanations, a reproducible input snapshot (rules, versions, location,
  engine version).
- ML evaluation module (models, migration, API, metrics library, live evaluators, synthetic benchmarks, exports, dashboard).
- Reports: location, coverage, applied rule versions, verification status, plain explanations, reviewer
  comments, corrections (original → suggested), limitations, disclaimer; monochrome.
- Assistant: simple / technical explanation modes, separation of regulation categories, exact
  "Information not available — manual verification required." wording, citations with jurisdiction,
  effective date and verification status, location-aware retrieval.
- UI: monochrome + Montserrat design system, status patterns, location selector, guided 8-step workflow,
  coverage table, unverified-rules switch, evaluation dashboard, plainer copy.

## Second round: RASE transformation (research upgrade)

Goal: turn the project from an app into a research contribution that continues the base paper (Al-Turki et al.,
IEEE Access 2024). That paper tags regulation text with RASE using LLMs; it does not execute the tags. This round does.

- **RASE engine** (`backend/app/compliance/rase.py`): requirement / applicability / selection / exception clauses
  in three-valued logic, unit conversion, low-confidence and conflict handling, plain-language sentences, and a
  full decision trace. Old single-threshold rules are converted automatically, so all earlier tests still pass.
- **Decision trace** stored on every finding (`decision_trace`) and shown as "Why this result?" in the UI.
- **Andhra Pradesh rule pack** (`ap_rules.py`): 10 rules from the AP Building Rules 2017, with clause and table
  references, marked NEEDS REVIEW; occupancy type added to projects.
- **Rule Studio** (`/rule-studio`, `/api/rule-studio/*`): text → draft RASE (rule-based or LLM converter) → edit →
  test → admin approval (needs source and clause) → versioned rule; reject; YAML export. `ADMIN_EMAILS` decides who is admin.
- **Extraction metrics** after the base paper (text similarity with chunk penalty, structural similarity with
  graph edit distance) plus clause P/R/F1, value accuracy and exact-rule rate; new evaluators for the rule-based
  and LLM converters and an LLM-as-judge baseline in the ML Evaluation module.
- **Research kit** (`research/`): an experiment runner, a 36-case AP test set, a property-based safety suite, a labelling
  kit for expert ground truth, and a paper draft.
- Migration `5b294a79bfbe`; 9 new backend tests; 2 new e2e tests.

## Third round: final enhancement (branch `final-enhancement`, checkpoint tag `checkpoint-before-final-enhancement`)

See [GAP_ANALYSIS.md](GAP_ANALYSIS.md) for what was found and why.

**Bugs fixed**
- Automatically extracted values of calibrated drawings were stored as human-verified, bypassing the low-confidence check.
- Correcting a detected object overwrote the prediction with no record of the previous value.
- A verified correction that disagreed with the extraction was flagged as a conflict, so the rule stayed NEEDS REVIEW.
- The GIS eligibility result always linked the Maharashtra RERA portal, whatever the State.
- The IFC parser labelled model objects VERIFIED, assumed metres, and reported no space areas.
- Groq calls had no time-out.

**Added**
- Expert review workflow (confirm / correct / reject, audit trail, automatic re-run, export as ground truth), per-value
  provenance (measured / inferred / estimated, method, layer, entity, assumptions).
- Context-dependent thresholds (FSI, coverage, height, parking, side/rear setbacks) that need reviewer confirmation per project.
- Ten-layer coverage matrix, official source register for AP, Telangana, Maharashtra, Karnataka, exact wording for
  uncovered jurisdictions, rule amendment date and source-document version; Telangana source registered (no rules: see REGULATORY_COVERAGE.md).
- Evaluation: group-aware splits, drawing-level leakage check, held-out flag, honesty warnings, label verification, provenance status.
- AI guard: injection detection, approval/contradiction correction, unsupported-reference flags; adversarial tests.
- Reports v3: extraction summary with basis, automated vs human-reviewed findings, evidence traces, unverified-rule
  warning, expert reviews, evaluation metrics, report version and id.
- GIS: data sources labelled non-authoritative, warning when no official GIS is available.
- IFC: units, space geometry, declared-quantity cross-check, parameters, unsupported entities; synthetic IFC4 sample and generator.
- Measured performance (PERFORMANCE.md); Framer Motion follows reduce-motion; adaptive 3D resolution.
- Docs: ARCHITECTURE, DATABASE, PERFORMANCE, GAP_ANALYSIS; updated coverage, CAD, evaluation, API, deployment, tests.
- Migration `2b9c7d9a9783`; 36 new backend tests; 2 new e2e tests plus opt-in performance and screenshot specs.

## Not done / remaining work

- No State's rules are verified yet: verified rules need official documents and a qualified reviewer.
- Telangana rules are not encoded (no consolidated official text of the amended 2012 rules was found).
- Fire, environment, accessibility and NBC layers have no rules for any State.
- 3D viewer runs at 30 fps with software rendering; not measured on GPU hardware.
- Calibrated extraction confidence, and evaluation on real (non-synthetic) drawings, need labelled real data.
- DWG conversion, PDF/raster/IFC extraction quality and GIS behaviour were left as they were.
- Not every legacy page's copy was rewritten into plain English; the main workflow pages were.
