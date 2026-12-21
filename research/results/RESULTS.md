# Experiment results

Generated 2026-12-21T08:15:18 · commit `unknown` · Python 3.13.18

Produced by `research/experiments/run_experiments.py`. Every number below was computed by that script in this run.

## E1 · Regulation text → RASE extraction

| Split / system | n | Text sim. | Structural sim. | Clause P | Clause R | Clause F1 | Value acc. | Exact rule |
|---|---|---|---|---|---|---|---|---|
| development/rule_based | 17 | 0.803 | 0.904 | 0.944 | 0.944 | 0.944 | 1.000 | 0.882 |
| development/llm | — | skipped: GROQ_API_KEY is not configured. |||||||

The development split was used to build the rule-based extractor, so its score is optimistic. Report the held-out split once expert-labelled clauses exist (see `research/labelling_kit`).

## E2 · Rule checking

| Case set | n | Agreement | Cohen's κ | False PASS | Unsafe PASS | False FAIL |
|---|---|---|---|---|---|---|
| maharashtra_unit | 28 | 1.000 | 1.000 | 0 | 0 | 0 |
| andhra_pradesh | 36 | 1.000 | 1.000 | 0 | 0 | 0 |
| drawings_end_to_end | 96 | 0.917 | 0.829 | 0 | 0 | 0 |
| real_plans | — | no expert-labelled real plans yet (research/labelling_kit) | | | | |
| llm_judge | — | GROQ_API_KEY is not configured. | | | | |

Drawing cases: 8 disagreements, of which 8 are abstentions (the engine asked for human review instead of deciding). Abstentions cost reviewer time but never let a violation through.

Mismatches: none.


## Intervals and safety rates (95%)

Abstentions (NEEDS REVIEW, NOT DETECTED) are counted separately and never as PASS or FAIL. Intervals: Wilson for rates, percentile bootstrap for F1 and κ; none is shown below 10 items.

| Case set | n | Agreement | False PASS rate | Unsafe PASS rate | False FAIL rate | Abstention rate |
|---|---|---|---|---|---|---|
| maharashtra_unit | 28 | 100.0% [87.9, 100.0] | 0.0% [0.0, 32.4] | 0.0% [0.0, 17.6] | 0.0% [0.0, 27.8] | 32.1% [17.9, 50.7] |
| andhra_pradesh | 36 | 100.0% [90.4, 100.0] | 0.0% [0.0, 22.8] | 0.0% [0.0, 12.5] | 0.0% [0.0, 29.9] | 22.2% [11.7, 38.1] |
| drawings_end_to_end | 96 | 91.7% [84.4, 95.7] | 0.0% [0.0, 10.7] | 0.0% [0.0, 10.7] | 0.0% [0.0, 5.7] | 8.3% [4.3, 15.6] |

Drawing cases, Cohen's κ: 0.829 [0.722, 0.931].
E1 development/rule_based, clause F1: 0.944 [0.846, 1.000].

### Drawing cases: confusion matrix (rows = expected, columns = predicted)

| | PASS | FAIL | NEEDS REVIEW |
|---|---|---|---|
| **PASS** | 60 | 0 | 4 |
| **FAIL** | 0 | 28 | 4 |
| **NEEDS REVIEW** | 0 | 0 | 0 |

### Error analysis: every drawing-case disagreement

By drawing: plan_11.dxf: 8 (units: unitless, labels: offset).

| Case | Drawing | Rule | Expected | Predicted | Why (engine) |
|---|---|---|---|---|---|
| plan_11:UDCPR-COV-01 | plan_11.dxf | UDCPR-COV-01 | PASS | NEEDS REVIEW | Our reading of the ground coverage has low confidence (0.50). |
| plan_11:UDCPR-SB-REAR-01 | plan_11.dxf | UDCPR-SB-REAR-01 | FAIL | NEEDS REVIEW | Our reading of the rear setback (open space at the back) has low confidence (0.45). |
| plan_11:UDCPR-SB-SIDE-L-01 | plan_11.dxf | UDCPR-SB-SIDE-L-01 | PASS | NEEDS REVIEW | Our reading of the left side setback has low confidence (0.45). |
| plan_11:UDCPR-SB-SIDE-R-01 | plan_11.dxf | UDCPR-SB-SIDE-R-01 | FAIL | NEEDS REVIEW | Our reading of the right side setback has low confidence (0.45). |
| plan_11:UDCPR-CORR-01 | plan_11.dxf | UDCPR-CORR-01 | FAIL | NEEDS REVIEW | Our reading of the corridor width has low confidence (0.45). |
| plan_11:UDCPR-STAIR-01 | plan_11.dxf | UDCPR-STAIR-01 | PASS | NEEDS REVIEW | Our reading of the staircase width has low confidence (0.45). |
| plan_11:UDCPR-ROOM-AREA-01 | plan_11.dxf | UDCPR-ROOM-AREA-01 | PASS | NEEDS REVIEW | Our reading of the smallest habitable room area has low confidence (0.48). |
| plan_11:UDCPR-ROOM-WIDTH-01 | plan_11.dxf | UDCPR-ROOM-WIDTH-01 | FAIL | NEEDS REVIEW | Our reading of the smallest habitable room width has low confidence (0.48). |


## E3 · Safety, robustness and explainability properties

| Property | Checks | Violations |
|---|---|---|
| determinism | 64 | 0 |
| missing value never passes | 27 | 0 |
| low confidence never passes | 27 | 0 |
| unit invariance | 106 | 0 |
| trace complete | 57 | 0 |

## E4 · Progressive active learning (base paper Sec. III-C, without fine-tuning)

Synthetic phrasing-variant set: 24 pool clauses (reviewed by a simulated expert, 4 per round) and 12 test clauses never shown to the learner. Averaged over 20 seeds. The rule-based converter learns new words from each approved rule (no model weights change).

| Strategy | F1 before | F1 after all rounds | Mean F1 over rounds | Rounds to 90 % of final | Reviewed drafts that needed correction |
|---|---|---|---|---|---|
| Review High-confidence first (base paper) | 0.250 | 0.889 | 0.625 | 5 | 14.950 of 24 |
| Review Low-confidence first (ours) | 0.250 | 0.889 | 0.701 | 3 | 15.300 of 24 |
| Random order | 0.250 | 0.889 | 0.662 | 4 | 15.000 of 24 |

Clause F1 on the test clauses after each round:

| Round | Reviewed | Review High-confidence first (base paper) | Review Low-confidence first (ours) | Random order |
|---|---|---|---|---|
| 0 | 0 | 0.250 | 0.250 | 0.250 |
| 1 | 4 | 0.408 | 0.509 | 0.479 |
| 2 | 8 | 0.554 | 0.679 | 0.630 |
| 3 | 12 | 0.670 | 0.820 | 0.714 |
| 4 | 16 | 0.760 | 0.876 | 0.811 |
| 5 | 20 | 0.840 | 0.886 | 0.860 |
| 6 | 24 | 0.889 | 0.889 | 0.889 |

Does the confidence estimate separate good drafts from bad ones? (exact-rule rate inside each pool)

| When | High pool (n, exact) | Low pool (n, exact) |
|---|---|---|
| Before learning, all clauses | 2, 1.000 | 34, 0.000 |
| After learning, test clauses | 11, 0.909 | 1, 0.000 |

Errors left after learning from the whole pool:
- PV-T02 (HIGH pool): “The lobby in front of the lifts shall have a minimum width of 2 m.” → predicted ['front_setback_m']
- PV-T10 (LOW pool): “Every bedroom shall have an area of not less than 10 sq.m.” → predicted nothing

The simulated expert returns the reference annotation, so this measures how fast the converter can learn, not how accurate a real expert is. Real expert-reviewed clauses are needed before reporting it as a result.


## Reproducibility

Python 3.13.18 on Linux-6.18.44-fc-v3140-x86_64-with-glibc2.39 (2 CPUs). Packages: fastapi 0.168.3, sqlalchemy 2.0.59, ezdxf 1.4.5, networkx 3.7, scipy 1.18.1, numpy 2.5.5, scikit-learn 1.10.0.
Seeds: bootstrap 7 (2000 resamples); E4 seeds 0..19. No step uses the network unless an LLM key is configured.

```bash
cd backend && pip install -r requirements.txt
python ../research/experiments/run_experiments.py
```

Input files (SHA-256, first 16 hex characters):

- `backend/app/evaluation/benchmarks/cad_extraction_benchmark.json` `901848c987ae4733`
- `backend/app/evaluation/benchmarks/classification_example.json` `3dc2aa7bb84c58d9`
- `backend/app/evaluation/benchmarks/compliance_ap_cases.json` `f0e460c8d9125087`
- `backend/app/evaluation/benchmarks/compliance_end_to_end_cases.json` `3427ca1e7c6a460a`
- `backend/app/evaluation/benchmarks/compliance_unit_cases.json` `43ab6f809deff809`
- `backend/app/evaluation/benchmarks/rag_retrieval_queries.json` `1c8373865ebf6b65`
- `backend/app/evaluation/benchmarks/rase_extraction_reference.json` `693f68407281b085`
- `backend/app/evaluation/benchmarks/rase_phrasing_variants.json` `fba6520171ae5b89`
- `sample-data/sample_compliant_residence.dxf` `c3d35908c36bc254`
- `sample-data/sample_noncompliant_residence.dxf` `48eb584a557aea99`
- `sample-data/sample_unitless_plan.dxf` `e43d49c9d93ef583`

## Honest limits

- Case sets are hand-written from the rule text and synthetic drawings; none come from real approved plans.
- Andhra Pradesh rules are transcribed from a secondary copy of G.O.Ms.No.119 and are marked NEEDS REVIEW; later amendments were not checked.
- LLM baselines are reported only when a key was configured during the run.
