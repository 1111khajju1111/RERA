# System architecture

RERA Auditor AI gives preliminary compliance decision support for building plans in India. It reads
drawings, checks them against location-specific rules with a deterministic engine, explains each result,
and measures its own components against labelled data. It does not approve plans.

## Technology stack

| Layer | Technology |
|---|---|
| Front end | Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, Framer Motion, TanStack Query, Zustand, Recharts, React Three Fiber / drei (3D), MapLibre (GIS), self-hosted Montserrat |
| Back end | Python 3.11+, FastAPI, SQLAlchemy 2, Alembic, Pydantic 2 |
| Database | PostgreSQL 15+ (pgvector optional; JSONB vector fallback) |
| Drawings | ezdxf (DXF), IfcOpenShell (IFC), PyMuPDF (PDF), OpenCV + Tesseract (raster), Shapely (geometry) |
| AI | Groq LLM (optional) for explanations and rule drafting; local-hash or hosted embeddings for retrieval |
| Reports | ReportLab (PDF), python-docx (DOCX), openpyxl (XLSX) |
| Tests | pytest, Vitest + Testing Library, Playwright |
| Deployment | Render (API, `render.yaml`), Vercel (front end, `frontend/vercel.json`), Docker Compose for local |

## Data flow

```
 upload (DXF / IFC / PDF / image)
      │
      ▼
 parsers ──► detected objects, rooms, extracted parameters
      │        each value carries provenance: basis (measured / inferred / estimated), method,
      │        CAD layer, source entity, confidence, needs-verification
      ▼
 expert review (optional) ──► confirm / correct / reject; the system's value is kept;
      │                        audit trail; rules re-run; reviewed values can become a dataset
      ▼
 jurisdiction registry (28 States + 8 UTs) ──► only rules for this State + central RERA rules
      │
      ▼
 RASE rule engine (deterministic, three-valued) ──► PASS / FAIL / NOT DETECTED / NEEDS REVIEW / NOT APPLICABLE
      │                                              + decision trace for every rule
      ├──► reports (PDF / DOCX / XLSX)
      ├──► AI assistant: explains with retrieved sources; guarded; never changes a result
      └──► ML evaluation: the same parser / engine / retriever scored on labelled datasets
```

## Back-end modules (`backend/app`)

| Module | What it does |
|---|---|
| `api/` | HTTP routes, one file per area (projects, drawings, compliance, reviews, evaluation, rule studio, chat, GIS and reports, jurisdictions) |
| `cad/dxf_parser.py` | DXF layers, walls, closed polygons, rooms and labels, doors/windows/blocks, dimensions, units; per-parameter provenance |
| `cad/multi_format_parser.py` | IFC (units, spaces from geometry, declared quantities, door/window sizes, unsupported entity report), PDF and raster pipelines |
| `cad/scene_3d.py` | 3D scene for the viewer |
| `compliance/rase.py` | RASE rule semantics and evaluation with decision traces |
| `compliance/engine.py` | Collects parameters (verified values take precedence), selects rules by jurisdiction, applies context-dependent thresholds, records runs and findings |
| `compliance/seed_rules.py`, `ap_rules.py` | Starter rules (Maharashtra, Karnataka, central RERA) and the Andhra Pradesh pack, all NEEDS REVIEW |
| `jurisdictions/` | Registry of States and UTs, live coverage matrix, official source register |
| `rase_extraction/` | Regulation text → RASE: rule-based and LLM converters, base-paper metrics |
| `evaluation/` | Metrics library, live evaluators, datasets, splits, leakage checks |
| `services/review_service.py` | Expert reviews, threshold confirmation, ground-truth export |
| `services/ai_guard.py` | Prompt-injection detection and the answer guard |
| `rag/` | Chunking, embeddings, retrieval with location filtering |
| `reports/` | Report generators |
| `gis/` | Geocoding, nearby features, footprint transform, preliminary eligibility |
| `corrections/` | Suggested design corrections (the original drawing is never changed) |

## Compliance engine methodology

1. **Rule selection.** A project's State code maps to its rule-set keys (for example `IN-AP`). Only those rules and
   central RERA rules apply; one State's rules are never applied to another.
2. **Parameters.** Values come from extraction, the building record and reviewer input. A person-verified value
   outranks an unverified extraction and settles a disagreement; two unverified values that disagree by more than
   15 % are marked as a conflict.
3. **Evaluation (RASE).** Each clause is true, false or unknown. Unknown means missing, conflicting, or an
   unverified reading below 0.55 confidence. Applicability (AND), selection (OR) and exceptions (OR) decide whether
   the rule applies; requirements decide PASS or FAIL. A rule never passes with an unknown requirement.
4. **Context-dependent thresholds.** Rules whose limit depends on the plot (FSI, coverage, height, parking,
   side/rear setbacks) return NEEDS REVIEW until a reviewer confirms, for the project, that the stored table row
   applies. The explanation still states what the result would be.
5. **Explanation.** Each finding stores what was checked, the regulation and clause, why it applies, the measurement
   used, the threshold, the result, the reason, rule version and verification status, and the decision trace.
6. **Reproducibility.** Each run stores an input snapshot (rules and versions, location, engine version). The same
   input always gives the same output (tested on 64 cases).

RERA statutory duties (for example carpet-area disclosure) are document-evidence rules, kept apart from physical
building rules in the engine, the UI and the reports.

## RAG architecture

Regulation documents are split into clause-sized chunks with clause, page, jurisdiction, effective date and
verification status. Retrieval uses vector similarity (pgvector, or a JSONB fallback) filtered to the project's
rule-set keys. The assistant receives at most four passages, wrapped as untrusted text. Answers pass through
`ai_guard`:

- injection attempts in the question are flagged and the model is told not to follow them;
- answers claiming approval or compliance while the latest run has FAIL / NEEDS REVIEW / NOT DETECTED findings get a
  correction from the rule engine appended;
- clause references not found in the retrieved passages or the project's rules are listed as unsupported.

Groq calls time out after `GROQ_TIMEOUT_SECONDS` (default 20) with one retry. Without a key, the assistant says it is
unavailable and shows the retrieved passages.

## Front end

| Route | Purpose |
|---|---|
| `/` | Dashboard, guided sample demo |
| `/projects`, `/projects/[id]` | Guided workflow: upload, check measurements (review panel), 2D/3D, compliance with traces and threshold confirmation, corrections and assistant, GIS, reports |
| `/regulations` | Coverage matrix for all 36 jurisdictions, regulation library, retrieval |
| `/rule-studio` | Regulation text → reviewed RASE rule |
| `/evaluation` | Datasets, live and uploaded evaluations, history, comparison, exports |
| `/compliance`, `/viewer-2d`, `/viewer-3d`, `/gis`, `/reports`, `/analytics`, `/activity` | Cross-project views |

Design: black, white and grey only; Montserrat; status shown by icon + word + pattern, never by colour alone; motion
respects the operating system's reduce-motion setting (CSS and Framer Motion).
