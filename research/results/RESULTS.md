# Experiment results

Generated 2026-12-12T18:27:35 · commit `1ff10e6` · Python 3.13.18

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


## E3 · Safety, robustness and explainability properties

| Property | Checks | Violations |
|---|---|---|
| determinism | 64 | 0 |
| missing value never passes | 27 | 0 |
| low confidence never passes | 27 | 0 |
| unit invariance | 106 | 0 |
| trace complete | 57 | 0 |

## Honest limits

- Case sets are hand-written from the rule text and synthetic drawings; none come from real approved plans.
- Andhra Pradesh rules are transcribed from a secondary copy of G.O.Ms.No.119 and are marked NEEDS REVIEW; later amendments were not checked.
- LLM baselines are reported only when a key was configured during the run.
