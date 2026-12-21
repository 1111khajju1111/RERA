# API reference

Generated from the live FastAPI OpenAPI schema. Interactive docs: `http://localhost:8000/docs`. All endpoints except auth, `/health` and `GET /api/jurisdictions` need `Authorization: Bearer <token>`.

## AI Assistant

| Method | Path | Summary |
|---|---|---|
| GET | `/api/chat/project/{project_id}/history` | Get Chat History |
| DELETE | `/api/chat/project/{project_id}/history` | Clear Chat History |
| POST | `/api/chat/project/{project_id}` | Send Chat Message |

## Activity & Audit History

| Method | Path | Summary |
|---|---|---|
| GET | `/api/activity/project/{project_id}` | Get Project Activity |

## Audit Reports

| Method | Path | Summary |
|---|---|---|
| POST | `/api/reports/project/{project_id}/generate` | Generate Audit Report |
| GET | `/api/reports/project/{project_id}` | List Project Reports |
| GET | `/api/reports/{report_id}/download` | Download Report |

## Authentication

| Method | Path | Summary |
|---|---|---|
| POST | `/api/auth/register` | Register |
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/logout` | Logout |
| POST | `/api/auth/forgot-password` | Forgot Password |
| POST | `/api/auth/reset-password` | Reset Password |

## Automated Corrections

| Method | Path | Summary |
|---|---|---|
| GET | `/api/corrections/project/{project_id}` | List Corrections |
| POST | `/api/corrections/project/{project_id}/generate` | Generate Corrections |
| POST | `/api/corrections/{proposal_id}/decide` | Decide Correction |
| POST | `/api/corrections/project/{project_id}/undo` | Undo Last Correction |
| POST | `/api/corrections/project/{project_id}/recheck` | Recheck Proposed Compliance |

## Buildings

| Method | Path | Summary |
|---|---|---|
| GET | `/api/buildings/project/{project_id}` | List Buildings |
| POST | `/api/buildings/project/{project_id}` | Create Building |
| PATCH | `/api/buildings/{building_id}` | Update Building |
| GET | `/api/buildings/{building_id}/floors` | List Floors |
| POST | `/api/buildings/{building_id}/floors` | Upsert Floor |

## CAD Intelligence

| Method | Path | Summary |
|---|---|---|
| PUT | `/api/cad/{drawing_id}/layers` | Update Layer Mapping |

## Compliance

| Method | Path | Summary |
|---|---|---|
| POST | `/api/compliance/project/{project_id}/run` | Execute Compliance Run |
| GET | `/api/compliance/project/{project_id}/runs` | List Compliance Runs |
| POST | `/api/compliance/project/{project_id}/review` | Submit Finding Review |

## Compliance Analytics

| Method | Path | Summary |
|---|---|---|
| GET | `/api/analytics` | Get Compliance Analytics |

## Compliance Rules

| Method | Path | Summary |
|---|---|---|
| GET | `/api/rules` | List Rules |
| POST | `/api/rules` | Create Rule |

## Drawings

| Method | Path | Summary |
|---|---|---|
| GET | `/api/drawings/project/{project_id}` | List Drawings |
| GET | `/api/drawings/{drawing_id}/details` | Get Drawing Details |
| GET | `/api/drawings/{drawing_id}/image/{kind}` | Get Drawing Image |
| POST | `/api/drawings/{drawing_id}/calibrate` | Calibrate Raster Drawing |
| POST | `/api/drawings/{drawing_id}/3d-scene` | Build 3D Scene |

## Extraction

| Method | Path | Summary |
|---|---|---|
| GET | `/api/extraction/project/{project_id}/parameters` | List Project Parameters |
| POST | `/api/extraction/project/{project_id}/parameters` | Upsert Manual Parameter |

## GIS & Site Eligibility

| Method | Path | Summary |
|---|---|---|
| GET | `/api/maps/project/{project_id}` | Get Project Map Analyses |
| POST | `/api/maps/project/{project_id}/analyze` | Analyze Site And Georeference |

## Guided Sample Demo

| Method | Path | Summary |
|---|---|---|
| POST | `/api/projects/{project_id}/load-sample-demo` | Load Sample Demo |

## Health

| Method | Path | Summary |
|---|---|---|
| GET | `/health` | Health Check |

## Historical Disasters

| Method | Path | Summary |
|---|---|---|
| POST | `/api/disasters/project/{project_id}/analyze` | Analyze Historical Disasters |
| GET | `/api/disasters/project/{project_id}` | List Historical Disasters |

## Jurisdictions

| Method | Path | Summary |
|---|---|---|
| GET | `/api/jurisdictions` | List Jurisdictions |
| GET | `/api/jurisdictions/{code}` | Get Jurisdiction Detail |

## ML Evaluation

| Method | Path | Summary |
|---|---|---|
| GET | `/api/evaluation/tasks` | List Tasks |
| GET | `/api/evaluation/datasets` | List Datasets |
| POST | `/api/evaluation/datasets` | Create Dataset |
| GET | `/api/evaluation/datasets/{dataset_id}` | Get Dataset |
| DELETE | `/api/evaluation/datasets/{dataset_id}` | Delete Dataset |
| POST | `/api/evaluation/datasets/{dataset_id}/versions` | Add Dataset Version |
| POST | `/api/evaluation/datasets/{dataset_id}/versions/{version_id}/split` | Split Dataset Version |
| POST | `/api/evaluation/samples/install` | Install Sample Datasets |
| POST | `/api/evaluation/runs` | Run Uploaded Evaluation |
| GET | `/api/evaluation/runs` | List Runs |
| POST | `/api/evaluation/runs/live` | Run Live Evaluation |
| GET | `/api/evaluation/runs/{run_id}` | Get Run |
| DELETE | `/api/evaluation/runs/{run_id}` | Delete Run |
| GET | `/api/evaluation/compare` | Compare Runs |
| GET | `/api/evaluation/runs/{run_id}/export` | Export Run |

## Objects

| Method | Path | Summary |
|---|---|---|
| PATCH | `/api/objects/{object_id}` | Correct Detected Object |

## Projects

| Method | Path | Summary |
|---|---|---|
| GET | `/api/projects/dashboard/summary` | Get Dashboard Summary |
| GET | `/api/projects` | List Projects |
| POST | `/api/projects` | Create Project |
| GET | `/api/projects/{project_id}` | Get Project |
| PATCH | `/api/projects/{project_id}` | Update Project |
| DELETE | `/api/projects/{project_id}` | Delete Project |
| GET | `/api/projects/{project_id}/settings` | Get Project Settings |
| PATCH | `/api/projects/{project_id}/settings` | Update Project Settings |
| PUT | `/api/projects/{project_id}/settings/rule-engine` | Toggle Rule Engine |
| PUT | `/api/projects/{project_id}/settings/rag` | Toggle Rag |
| GET | `/api/projects/{project_id}/site` | Get Project Site |
| PUT | `/api/projects/{project_id}/site` | Upsert Project Site |

## RAG Retrieval

| Method | Path | Summary |
|---|---|---|
| POST | `/api/rag/search` | Rag Search |

## Regulatory Library

| Method | Path | Summary |
|---|---|---|
| GET | `/api/regulations` | List Regulations |
| GET | `/api/regulations/{regulation_id}/chunks` | Get Regulation Chunks |
| POST | `/api/regulations/upload` | Upload Regulation Document |

## Expert Review

| Method | Path | Summary |
|---|---|---|
| GET | `/api/reviews/project/{project_id}` | Audit trail of human reviews (newest first) |
| POST | `/api/reviews/project/{project_id}/parameters` | Confirm / correct / reject an extracted measurement; re-runs rules and returns the findings that changed |
| POST | `/api/reviews/objects/{object_id}` | Confirm / correct / reject a detected object; the original prediction is kept |
| POST | `/api/reviews/project/{project_id}/thresholds` | Confirm (note required) or withdraw that a context-dependent rule's stored limit applies to this plot |
| GET | `/api/reviews/project/{project_id}/ground-truth` | Reviewed measurements as regression records (`y_true` reviewer, `y_pred` system) |
| POST | `/api/reviews/project/{project_id}/ground-truth/dataset` | Save them as an evaluation dataset (new version on re-export) |

Also new: `POST /api/evaluation/datasets/{id}/versions/{vid}/label-verification`; split requests accept `group_by`;
runs return `is_held_out_test`; chat responses return `safety_flags`; GIS responses return `data_sources`,
`official_gis_available` and `warning`; `GET /api/jurisdictions` coverage includes `status_label` and `matrix`.

## Rule Studio

| Method | Path | Summary |
|---|---|---|
| GET | `/api/rule-studio/status` | Which converters are available, parameter vocabulary, occupancy types, whether you are an admin |
| POST | `/api/rule-studio/extract` | Text → draft RASE rules (`extractor`: `heuristic` or `llm`; optional source document, clause, page, URL, state; up to 40 clauses) |
| GET | `/api/rule-studio/drafts` | Your drafts (admins see all) |
| PATCH | `/api/rule-studio/drafts/{id}` | Edit a draft's RASE or source fields (re-validated) |
| POST | `/api/rule-studio/drafts/{id}/test` | Evaluate a draft on example parameters; returns status, explanation and trace |
| POST | `/api/rule-studio/drafts/{id}/approve` | Admin only; needs source document and clause; creates a versioned rule marked NEEDS REVIEW |
| POST | `/api/rule-studio/drafts/{id}/reject` | Reject with notes |
| GET | `/api/rule-studio/drafts/{id}/export` | The draft as YAML |
| GET | `/api/rules/verification-audit` | Every active rule with its verification status and evidence completeness; VERIFIED rules that lack evidence |
| GET | `/api/rules/{id}` | One rule with its 12-item verification checklist, matching passages of the uploaded official document, and version history |
| PATCH | `/api/rules/{id}/evidence` | Admin only. Authority, page, official URL or uploaded copy, effective / amendment / superseded dates, official clause text. Changing evidence on a VERIFIED rule withdraws the verification |
| POST | `/api/rules/{id}/verify` | Admin only. Reviewer name, qualification, amendments-checked-through date and confirmation; refused with the list of missing items until every checklist item holds |
| POST | `/api/rules/{id}/unverify` | Admin only. Withdraw a verification with a reason |
| GET | `/api/rule-studio/drafts?order=low_first&pool=LOW` | Review queue: `order` = `newest`, `low_first`, `high_first` (drafts still under review first); `pool` = `HIGH` or `LOW` |
| POST | `/api/rule-studio/structure` | Headings, numbered clauses and tables in pasted text, with the rule-like sentences and their clause paths |
| GET | `/api/rule-studio/active-learning` | Learning-loop status: round, approved examples, learned words, pending pools, expert-correction statistics, round history |
| POST | `/api/rule-studio/active-learning/rounds` | Admin only. Close a round: learn from approved rules, re-draft untouched Low-pool drafts, score the learner on the reference sets |
| GET | `/api/rule-studio/active-learning/training-pairs.jsonl` | Approved pairs in chat fine-tuning format (base paper, Algorithm 2) |
| GET | `/api/rule-studio/export-document?status=APPROVED` | All drafts as one nested YAML document (document → clause → RASE tags); `status` may be `ALL` |

`POST /api/rule-studio/extract` also accepts `use_structure` (default `true`): when the text has rule numbers,
sub-clauses or tables, each draft's clause reference is filled from them. Every draft returned now carries
`confidence`, `confidence_pool`, `confidence_signals`, `original_rase` (the machine prediction, never overwritten),
`edited_by_expert`, `learning_round` and `examples_used`.

Rules created through `POST /api/rules` may include `rase_spec`, which is validated. Every compliance finding now
includes `decision_trace`.

## Uploads

| Method | Path | Summary |
|---|---|---|
| POST | `/api/uploads/project/{project_id}` | Upload Drawing |
| GET | `/api/uploads/project/{project_id}` | List Project Uploads |
| GET | `/api/uploads/{file_id}` | Get Upload Status |

## Users

| Method | Path | Summary |
|---|---|---|
| GET | `/api/users/me` | Get Me |
| PATCH | `/api/users/me` | Update Me |
| GET | `/api/users/me/avatar` | Get My Avatar |
| POST | `/api/users/me/avatar` | Upload Avatar |
| DELETE | `/api/users/me/avatar` | Delete My Avatar |

## Vastu Advisory

| Method | Path | Summary |
|---|---|---|
| POST | `/api/vastu/project/{project_id}/analyze` | Run Vastu Analysis |
