# Gap analysis: final enhancement

Baseline: commit `41a2c6d` (the code delivered as `csp-main-transformed.zip`), tagged
`checkpoint-before-final-enhancement`. Work is on the `final-enhancement` branch.

Each requirement in the brief was checked against the code, not against the documentation.
"Done" means implemented and covered by a test that was run.

## Already in place (kept as is)

| Brief | Where |
|---|---|
| 28 States + 8 UTs selectable, live coverage status | `app/jurisdictions/india.py`, `coverage.py`, `/api/jurisdictions`, selector and coverage table |
| Jurisdiction-specific rule selection; RERA kept apart from physical rules | `applicable_rule_set_keys`, `is_statutory_rera`; e2e test: a Tamil Nadu project gets no Maharashtra rules |
| Deterministic engine with five outcomes; missing data never passes | `app/compliance/rase.py`, `engine.py`; property suite E3 (275 checks) |
| Explanation for each finding (what, which regulation, why it applies, measurement, threshold, result) | decision trace + plain explanation + source line |
| Rule versions, reviewer approval of rules | `RuleVersion`, Rule Studio admin approval |
| Dataset upload (CSV/JSON), versions, checksums, splits, duplicate ids, leakage of identical rows, metric safety (`null` → "Not enough data"), scikit-learn cross-checks | `app/evaluation/*`, `tests/test_evaluation_metrics.py` |
| Evaluation dashboard: dataset and system selectors, history, comparison, confusion matrix, exports | `frontend/app/evaluation` |
| Reports in PDF/DOCX/XLSX with rule versions, verification status, limitations | `app/reports/report_generator.py` |
| AI never changes outcomes (prompt level), untrusted excerpts fenced | `api/ai_and_corrections.py` |

## Gaps found and the plan

| # | Gap (brief part) | Severity | Plan / outcome |
|---|---|---|---|
| G1 | **Calibrated drawings mark every automatically extracted parameter as `is_verified=True`** (`drawing_service.py`). Verified values skip the low-confidence safety check, so machine output silently becomes trusted (3.3, 5) | Bug, high | Automatic extraction is never "verified"; only a person can verify **Done.** |
| G2 | **Correcting a detected object overwrites the prediction in place**, with no previous value and no separate expert record (3.3, 4.3) | Bug, high | New `expert_reviews` table holding the prediction snapshot, the expert value, reviewer, time and action; corrections keep the original; audit trail endpoint **Done.** |
| G3 | After a measurement correction, affected rules are not re-run automatically (4.3) | Medium | Re-run compliance on request and report which rules changed **Done.** |
| G4 | Expert-verified values cannot become an evaluation dataset; ground truth and predictions not kept apart (3.3) | Medium | Export expert reviews as a dataset (expert value = ground truth, original prediction = prediction), provenance "expert review" **Done.** |
| G5 | Row-level random splits put rows from the same drawing into train and test (3.4) | Medium | Group-aware splits (default group: drawing file) and a leakage check on shared drawings **Done.** |
| G6 | Runs on non-test splits are not marked as non-final (3.4) | Medium | Each run records `is_held_out_test`; UI and export label others "not a held-out test result" **Done.** |
| G7 | Dataset licence and labelling method optional and not shown; no label-verification record (3.1) | Low | Provenance fields required on upload, label verification status per version **Done (provenance shown, not forced on upload).** |
| G8 | Extracted parameters lack basis (measured / inferred / estimated), method, layer, source entity, needs-verification (4) | Medium | Provenance added by the parser, stored and shown **Done (DXF, IFC).** |
| G9 | IFC parsing never tested with a real IFC file (4.2) | Medium | Generate an IFC4 file with IfcOpenShell, test parsing and unsupported-entity handling **Done.** |
| G10 | Rule records lack amendment date and source-document version; verification vocabulary differs from the brief (2.3) | Low | Columns + migration; five-status vocabulary with `NEEDS REVIEW` kept as an alias **Done (NEEDS REVIEW shown as NEEDS HUMAN REVIEW).** |
| G11 | Coverage shows rule counts but not per-category coverage (RERA source, State rules, local bye-laws, fire, accessibility, verified rules) (2.4) | Medium | Category matrix computed from the database, with official State RERA portals for the priority States **Done.** |
| G12 | Wording for jurisdictions without verified rules differs from the brief (2.4) | Low | Use the exact sentence **Done.** |
| G13 | Telangana has no rules (2.4, priority 2) | — | Add only what can be sourced from an official document; otherwise record it as pending with the source to use. No invented rules **Source registered; no rules (see REGULATORY_COVERAGE.md).** |
| G14 | Groq calls have no timeout; no output guard if the model approves a non-compliant building; no adversarial tests (7) | High | Timeout and retry limit; answer guard; injection detection; adversarial tests with a stubbed model **Done.** |
| G15 | Reports do not separate automated vs human-reviewed findings or estimated vs verified measurements; no report version; banned wording unchecked (8) | Medium | New report sections, report version, test for forbidden phrases **Done.** |
| G16 | GIS: external data not labelled as non-authoritative in API responses (6) | Low | Source labels and warning in responses and UI **Done (plus a wrong-State link bug fixed).** |
| G17 | Animation performance never measured (9) | Medium | Playwright frame-time measurement for navigation, modal, charts and the 3D viewer; reduced-motion check; results documented with the hardware caveat **Done (PERFORMANCE.md).** |
| G18 | Distribution ZIP included `.git` (11) | Low | Clean ZIP built from `git archive` plus a check script **Done.** |
| G19 | Documentation lacks architecture, database structure and methodology pages (12) | Low | New docs **Done.** |

## Needs material we do not have

Official gazette copies checked by a qualified reviewer (to mark any rule VERIFIED); real approved plans and expert
labels; a Groq key for live LLM tests; internet access for the geocoder and map tiles. The framework for each is
built; the docs list what is still needed.
