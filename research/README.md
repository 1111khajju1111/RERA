# Research kit

| Folder | What it is |
|---|---|
| `experiments/run_experiments.py` | Runs E1 (text → RASE), E2 (rule checking) and E3 (safety properties). No database or network needed. LLM rows run when a key is configured |
| `results/` | `RESULTS.md` and `results.json` from the last run, with the commit hash |
| `labelling_kit/` | Guide, CSV templates and `build_dataset.py` for an expert-labelled held-out test set and real-plan labels, with inter-annotator agreement |
| `paper/paper_draft.md` | Conference-paper draft built on the measured results, with a pre-submission checklist |

```bash
cd backend
python ../research/experiments/run_experiments.py
```

The backend test `test_ap_case_set_and_engine_properties` runs E2 and E3 on every `pytest`, so a change that breaks a
safety property fails the build.
