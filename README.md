# RERA AUDITOR AI

**Intelligent framework for automated building compliance checking using CAD/BIM models, for India.**

Upload a drawing (DXF, IFC, PDF or image), choose where in India the building is, and get a rule-by-rule result:
the measurement used and how it was obtained, the requirement, the regulation and clause, why the rule applies,
and whether the rule has been verified against the official document. Measurements can be checked and corrected by a
reviewer, and the rules re-run. This is decision support, **not** statutory approval.

![Project workflow](docs/screenshots/03_project.png)

## Read this before presenting results

- **No State's building rules are verified yet.** Andhra Pradesh (10 rules, AP Building Rules 2017), Maharashtra (12)
  and Karnataka (1) have rules marked NEEDS HUMAN REVIEW. The other 33 States/UTs show *"Rules not yet verified for this
  jurisdiction. Manual regulatory review is required."* Telangana's official source is registered, but no rules are
  encoded (see [docs/REGULATORY_COVERAGE.md](docs/REGULATORY_COVERAGE.md)).
- **All bundled datasets are synthetic.** High scores on clean synthetic plans do not predict accuracy on real
  drawings. The test cases were written by the project team, not by licensed experts.
- AI explanations never change a result, and the app never says a plan is approved or certified.

## Implemented (and tested) vs planned

| Area | Implemented and tested | Planned / needs external material |
|---|---|---|
| Location | 28 States + 8 UTs; jurisdiction-specific rule selection; 10-layer coverage matrix from the database; official RERA portals for AP, TS, MH, KA | official sources for the other 32; fire, environment, accessibility and NBC rules |
| Rules | RASE engine (three-valued, decision trace); AP pack; context-dependent thresholds need reviewer confirmation; versions; Rule Studio (text → reviewed rule); base paper's progressive active-learning loop with confidence pools, learning rounds and document-structure parsing ([alignment](docs/BASE_PAPER_ALIGNMENT.md)); Rule Register with official text side by side and a verification gate (no rule becomes VERIFIED without traceable evidence and a named reviewer) | gazette verification by a qualified reviewer; Telangana rules |
| Drawings | DXF (layers, walls, rooms, doors/windows, dimensions, units) with per-value provenance; IFC (units, space geometry, quantities, door/window sizes, unsupported entities); PDF/raster pipelines; 2D and 3D viewers | accuracy on real drawings; calibrated confidence; direct DWG |
| Expert review | confirm / correct / reject with audit trail; predictions never overwritten; automatic re-run; export as ground truth | — |
| Compliance | 5 outcomes; missing or doubtful data never passes; RERA duties separate; reproducible snapshots | — |
| ML evaluation | datasets with versions, provenance, label verification; group-aware splits and leakage checks; held-out flag; metrics cross-checked with scikit-learn; live evaluators; research experiments E1–E4 | expert-labelled held-out sets; real plans (labelling kit provided) |
| AI assistant | RAG with location filter and citations; injection detection; answer guard; time-outs; adversarial tests (stubbed model) | live-model evaluation (needs a Groq key) |
| Reports | PDF / DOCX / XLSX v3: extraction basis, automated vs human-reviewed, evidence, unverified-rule warnings, expert reviews | — |
| GIS | location, footprint overlay, OSM features, labelled as non-authoritative | authoritative cadastral/zoning data |
| Performance | measured (60 fps for UI, 2D; 30 fps 3D on software rendering); reduced motion respected | GPU measurements |

## Run locally

Requirements: Python 3.11+, Node 20+, PostgreSQL 15+ (pgvector optional).

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # set DATABASE_URL, secrets, ADMIN_EMAILS, optional GROQ_API_KEY
alembic upgrade head
uvicorn app.main:app --reload --port 8000              # API docs at http://localhost:8000/docs

# Frontend
cd ../frontend
npm install
cp .env.example .env.local                             # NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
npm run dev                                            # http://localhost:3000
```

After pulling this version, run `alembic upgrade head` once (new migrations `7c3e1f2a9b40` and `8d4f2b6c1e57`).

Try it: register → create a project → **Drawings** → upload `sample-data/sample_noncompliant_residence.dxf` → follow the
audit guide on the right (it shows the next step) → **Compliance Audit** → *Why this result?*. Then **Rule Studio** and
**Rule Register**. Sample files: `sample-data/` (DXF and a synthetic IFC4 model). The UI design is described in
`frontend/UI_REDESIGN.md`.

## Tests

```bash
cd backend && pytest -q                                  # 101 tests (needs PostgreSQL at DATABASE_URL)
cd frontend && npx vitest run && npx next build
cd frontend && npx playwright test                       # backend + frontend running; PW_CHROME_PATH=... for a system Chrome
cd frontend && PERF=1 npx playwright test tests/performance.spec.ts
cd backend && python ../research/experiments/run_experiments.py   # no database or network needed
```

Results, including what could not be run here: [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

## Documentation

| Topic | Document |
|---|---|
| **How the project follows and extends the base paper** (start here for reviews) | [BASE_PAPER_ALIGNMENT.md](docs/BASE_PAPER_ALIGNMENT.md) |
| Paper draft, figures and verified references | [research/paper](research/paper/paper_draft.md) |
| System architecture, technology stack, modules, compliance engine and RAG methodology | [ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Database structure and migrations | [DATABASE.md](docs/DATABASE.md) |
| API reference | [API.md](docs/API.md) |
| Regulatory source methodology, coverage matrix, seeded-rule review, adding a State | [REGULATORY_COVERAGE.md](docs/REGULATORY_COVERAGE.md) |
| CAD/BIM extraction methodology, provenance, review workflow, IFC | [CAD_EXTRACTION.md](docs/CAD_EXTRACTION.md) |
| ML evaluation methodology and dataset documentation | [EVALUATION.md](docs/EVALUATION.md) |
| Experiment results | [research/results/RESULTS.md](research/results/RESULTS.md) · paper draft [research/paper](research/paper/paper_draft.md) · [labelling kit](research/labelling_kit/README.md) |
| Performance (measured) | [PERFORMANCE.md](docs/PERFORMANCE.md) |
| Installation, environment, deployment and backups | this page · [ENVIRONMENT.md](docs/ENVIRONMENT.md) · [DEPLOYMENT.md](docs/DEPLOYMENT.md) |
| Testing | [TEST_RESULTS.md](docs/TEST_RESULTS.md) |
| Design system | [DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) |
| What changed, gaps found | [ENHANCEMENT_CHANGELOG.md](docs/ENHANCEMENT_CHANGELOG.md) · [GAP_ANALYSIS.md](docs/GAP_ANALYSIS.md) |
| Plan for the remaining project time | [AWARD_ROADMAP.md](docs/AWARD_ROADMAP.md) |
| Screenshots | [docs/screenshots](docs/screenshots) |

## Known limitations

- Rules are transcribed from secondary copies and are not verified; amendments after the source date were not applied.
- Fire, environmental, accessibility and NBC requirements are not encoded for any State.
- Extraction accuracy on real drawings is unmeasured; confidence scores are heuristic, not calibrated.
- Setbacks are inferred (orientation assumed) and widths of non-rectangular rooms are estimated; both are labelled.
- IFC: no plot boundary, setbacks or storey heights; PDF/raster values are estimates until reviewed.
- GIS uses public OpenStreetMap data; it is not ownership, zoning or title verification.
- The assistant guard is pattern-based; it catches the tested manipulations, not every possible one.

## Future improvements

1. Expert-labelled held-out clauses and real approved plans (labelling kit), then report held-out results.
2. Gazette verification of the AP rules; Telangana rules from the official amendment orders.
3. Fire, accessibility and NBC rule packs; setback tables by plot size.
4. Calibrated confidence from reviewed values; live LLM baselines with a key.
5. A usability study with town-planning staff.
