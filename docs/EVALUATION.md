# ML and system evaluation

The **Evaluation** page (`/evaluation`) and the `/api/evaluation/*` endpoints compute metrics from stored
ground-truth labels and real predictions. No score in the application is hard-coded.

## Two ways to get predictions

| Source | What happens | Recorded as |
|---|---|---|
| **Live evaluator** | This app's own component produces predictions now: the DXF parser (`cad_extraction`), the deterministic rule engine (`compliance_engine`) or the regulatory retriever (`rag_retrieval`). | `prediction_source = live:<evaluator>`, system version = app version + SHA-256 fingerprint of the evaluated source files |
| **Uploaded predictions** | You upload a CSV/JSON of predictions (joined to the ground truth by `id`), or the dataset already contains them. | `prediction_source = uploaded` or `embedded_in_dataset` |

Every run stores: dataset name, version and SHA-256 checksum, ground-truth source, system name and version,
configuration (positive class, IoU threshold, K values, split, jurisdiction filter), sample count, duration,
the full metric result, warnings, and up to 2,000 predictions. Runs can be exported as JSON, CSV and PDF and
compared side by side (2–6 runs). The comparison warns when runs used different tasks or dataset versions.

## Tasks and metrics

| Task | Metrics |
|---|---|
| Classification (binary / multiclass) | TP, TN, FP, FN, accuracy, precision, recall, sensitivity, specificity, F1, balanced accuracy, macro / micro / weighted F1, macro precision / recall, confusion matrix, ROC-AUC and PR-AUC (only when scores exist; one-vs-rest macro for multiclass), ROC and PR curves |
| Multi-label | subset accuracy, Hamming loss, micro / macro / weighted F1, per-label counts |
| Regression | MAE, MSE, RMSE, R², MAPE (zero ground truth excluded and reported), max error, mean bias, per-group MAE/RMSE, unit conversion (m/mm/cm/ft, sqm/sqft …) |
| Detection | greedy one-to-one IoU matching per class, precision, recall, F1, mean matched IoU, mAP@0.5 and mAP@0.5:0.95 (all-point interpolation, only when every prediction has a score) |
| Segmentation (polygons) | mean IoU, mean Dice, share of regions above the IoU threshold (Shapely geometry) |
| Retrieval (RAG) | Recall@K, Precision@K, nDCG@K, MRR, MAP, citation accuracy, latency mean / p50 / p95 |
| Compliance decisions | overall agreement, Cohen's κ, correct PASS / FAIL, false PASS, false FAIL, unsafe PASS, false-pass and false-fail rates, NOT DETECTED / NEEDS REVIEW / NOT APPLICABLE frequency, applicability errors, agreement by rule and by jurisdiction, confusion matrix |
| AI answers | **automated** lexical groundedness and relevance proxies, kept apart from **human-labelled** unsupported-claim rate, citation correctness and reviewer scores |
| RASE extraction (live: `rase_heuristic`, `rase_llm`) | text similarity with chunk penalty and structural similarity (graph edit distance) as in the base paper, clause precision / recall / F1, value accuracy, exact-rule rate, valid-output rate, per-kind counts |
| LLM-as-judge baseline (live: `llm_judge`) | the compliance-decision metrics above, for an LLM deciding on its own; needs a Groq key |
| CAD extraction benchmark (live) | parameter MAE / RMSE / R² per parameter, parameter extraction rate, room-outline IoU / Dice, room detection mAP, room-type classification with confusion matrix |

**Safety rules in the code** (`backend/app/evaluation/metrics.py`):

- A metric with a zero denominator, a missing class, missing scores or too few samples returns `null` with a
  reason in `warnings`. The UI shows "Not enough data". Nothing is replaced by 0 or 1.
- The positive class is shown with every binary result. If you don't set it, the one chosen is stated in a warning.
- Compliance-engine agreement is **not** labelled model accuracy. The rule engine is deterministic, not a trained model.
- Missing data predicted as PASS raises a specific warning.

Metrics are cross-checked against scikit-learn in `backend/tests/test_evaluation_metrics.py`.

The paper experiments use the same metric code through `research/experiments/run_experiments.py`; see
[research/results/RESULTS.md](../research/results/RESULTS.md).

## Datasets, versions and splits

- Upload CSV or JSON (a list of records, or `{"records": [...]}`). Limits: the configured upload size and 50,000 records.
- Each upload creates an **immutable version** with a checksum and a quality report: missing required fields,
  duplicate ids, label distribution, class imbalance, and **leakage suspects** (identical inputs in train and evaluation splits).
- `POST /datasets/{id}/versions/{vid}/split` makes a *new* version with seeded, optionally stratified
  train / validation / test assignments. The source version is never modified.
- Runs can be limited to a split (for example `test`) and a jurisdiction.

## Bundled SYNTHETIC benchmarks

`scripts/generate_evaluation_benchmarks.py` (seeded and reproducible) writes `backend/app/evaluation/benchmarks/`.
**All of it is synthetic and labelled as such.** Ground truth comes from the generator's own construction
values, never from the parser being evaluated.

| Dataset | Records | Notes |
|---|---|---|
| `cad_extraction_benchmark` | 12 DXF plans | metres, millimetres, feet and one unitless drawing; 4 plans with labels deliberately placed off-centre |
| `compliance_unit_cases` | 25 | boundaries, unit conversion, missing data, low confidence, conflicts, applicability, document-evidence rules |
| `compliance_end_to_end_cases` | 96 | drawing → parser → engine, with reference status computed from generator ground truth |
| `rag_retrieval_queries` | 9 | clause labels for the seeded excerpts |
| `classification_example` | 60 | simulated example of an uploaded prediction file, with scores |
| `regression_example` | 84 | simulated room-area predictions |

Install them for your account with **Add sample datasets** (`POST /api/evaluation/samples/install`).

### Results measured in this enhancement (live, on the synthetic benchmarks)

| Evaluation | Before the label-association fix | After |
|---|---|---|
| Room-type macro F1 (84 rooms) | 0.985 (2 staircases read as "wall") | 1.000 |
| Room detection mAP@0.5 | 0.972 | 1.000 |
| Parameter extraction rate | 0.981 (staircase width missing ×2, parking ×1) | 0.994 (parking ×1: the parser omits a count of zero) |
| Parameter MAE (all units, metres / sqm / %) | 0.00084 | 0.00083 |
| End-to-end compliance agreement (96 cases) | 0.896 | 0.917 |
| False PASS | 0 | 0 |
| NEEDS REVIEW share | 8.3 % | 8.3 % (all from the one unitless drawing, which is correctly not trusted) |
| Unit compliance cases (25) | — | agreement 1.000 |

**How to read these honestly:** the synthetic plans are axis-aligned rectangles on clean, conventionally named
layers. Near-perfect scores here show that the pipeline and the metrics work end to end. They do **not**
predict performance on real architectural drawings. The RAG benchmark runs over a corpus of only 4 seeded
passages, so its Recall@K for K ≥ 4 is uninformative, and the result says so in its warnings. Meaningful
claims need real drawings and expert-reviewed reference decisions, uploaded as new datasets.

## Leakage prevention and honest labelling (final enhancement)

- **Group-aware splits.** `POST …/split` keeps all records of one drawing (or project) in the same split. The group key
  is detected automatically (`drawing_file`, `drawing_id`, `group_id`, `source_file`, `project_id`, `plan_id`) or set
  with `group_by`; `group_by: null` gives a row-level split. Splits are deterministic for a seed and create a new
  version.
- **Leakage check.** The quality report flags any drawing/project that appears in training and in validation/test,
  besides identical rows across splits.
- **Held-out flag.** A run is a *held-out test result* only if every scored record is in the `test` split
  (`is_held_out_test`). Other runs carry the warning "Not a held-out test result" in the UI, CSV, JSON and PDF exports.
- **Warnings that travel with every run.** Synthetic data; labels not expert-verified; dataset version with leakage.
- **Provenance.** Each dataset shows whether data source, licence, ground-truth source and labelling method are
  stated, and which are missing.
- **Label verification.** `POST …/versions/{id}/label-verification` records UNVERIFIED / PARTIALLY_VERIFIED /
  EXPERT_VERIFIED, who checked and how. Records are not changed.
- **Expert ground truth from the application.** Measurements reviewed in a project can be exported as a dataset
  (reviewer value = ground truth, stored prediction = prediction). Predictions never become ground truth silently.

## Datasets shipped (all synthetic)

| File | Task | Records | Notes |
|---|---|---|---|
| `cad_extraction_benchmark.json` + `cad/plan_*.dxf` | CAD extraction | 12 drawings | generator construction values as ground truth; all in `test` split |
| `compliance_unit_cases.json` | compliance | 28 | Maharashtra rules, boundaries, units, missing / low-confidence / conflict, context-dependent thresholds |
| `compliance_end_to_end_cases.json` | compliance | 96 | 12 drawings × 8 rules; parsing + rule logic |
| `compliance_ap_cases.json` | compliance | 36 | Andhra Pradesh rules; expected statuses written from the rule tables before running the engine |
| `rag_retrieval_queries.json` | retrieval | 9 | |
| `rase_extraction_reference.json` | text → RASE | 17 | development split (the rule-based converter was built on it) |
| `classification_example.json`, `regression_example.csv` | examples | small | for trying uploads |
| `sample-data/sample_residence_synthetic.ifc` | IFC parser test | 1 model | IFC4, millimetres |

Real drawings and expert labels are not included. `research/labelling_kit` describes how to build them.
