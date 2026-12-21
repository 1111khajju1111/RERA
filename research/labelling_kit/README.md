# Labelling kit: building a real test set

Every number the project reports today comes from case sets the team wrote itself. A jury will ask
"who checked your ground truth?". This kit turns that weakness into a contribution: a small,
expert-labelled, held-out dataset for Andhra Pradesh that nobody tuned the system on.

There are two datasets, and each one feeds one experiment in `research/experiments/run_experiments.py`.

| Dataset | What one row is | Target size | Feeds |
|---|---|---|---|
| Clauses | One clause from an official AP regulation, written as RASE | 60–100 clauses | E1 extraction, held-out split |
| Drawings | One (drawing, rule) pair with the correct status | 20 drawings × applicable rules ≈ 150–250 rows | E2 rule checking on real plans |

## Who labels

- **Two annotators per item, working independently.** Final-year civil or architecture students are
  fine for a first pass; ask a faculty member from the Civil department, or a licensed architect or
  town-planning officer, to adjudicate disagreements.
- Write down every annotator's name, qualification and the date in `data/ANNOTATORS.md`. A jury will
  trust "labelled by two civil-engineering students, adjudicated by Dr. X (Civil)" far more than "labelled by us".
- Nobody who wrote the extractor or the rules should label the held-out clauses.

## Part 1: clauses → RASE

1. **Collect clauses** from the official G.O. PDF (G.O.Ms.No.119, 2017) and its amendments, preferably
   from the MA&UD or DTCP Andhra Pradesh website. Record the page number and URL. Do not use clauses
   already in `backend/app/evaluation/benchmarks/rase_extraction_reference.json`.
2. **One clause per `clause_id`; one CSV row per RASE part.** Copy `templates/clause_labels_template.csv`.

| Column | Meaning |
|---|---|
| `kind` | `requirement` (what must hold), `applicability` (when it applies, all must hold), `selection` (alternative situations, any one), `exception` (exempts) |
| `rase_id` | `R1, R2…`, `A1…`, `S1…`, `E1…` |
| `param` | one name from the vocabulary below; if none fits, write it in `notes` and leave the row out |
| `op` | `>=  <=  >  <  ==  !=  between  in  not_in  is_true  is_false  exists` |
| `value` | a number; for `in` / `not_in`, a list separated by `\|` (for example `Educational\|Commercial`) |
| `value_max` | only for `between` |
| `unit` | `m cm mm sqm % ratio spaces bool` |

**Vocabulary** (from `KNOWN_PARAMS`): staircase_width_m, stair_tread_cm, stair_riser_cm,
corridor_width_m, min_habitable_room_area_sqm, min_habitable_room_width_m, front_setback_m,
rear_setback_m, side_setback_left_m, side_setback_right_m, ground_coverage_pct, far_fsi,
parking_spaces, building_height_m, plot_area_sqm, road_width_m, dwelling_unit_area_sqm,
rain_water_harvesting_provided, rera_carpet_area_disclosure_provided, context.occupancy_type,
context.building_category.

**Labelling rules**

- "shall not be less than X" means `>= X`, and "shall not exceed X" means `<= X`.
- A table row ("Educational — 1.5 m") becomes one clause, with the row heading as an applicability.
- "Except for…" or "Provided that … need not…" becomes an `exception`.
- When the text is ambiguous, label your best reading and explain it in `notes`. Do not drop the clause.
- When a clause needs a quantity outside the vocabulary (for example fire-exit travel distance), list it in
  `notes` and skip it. These skips are themselves a finding: they measure how much of the code RASE covers.

3. **Build and measure agreement:**

```bash
cd backend
python ../research/labelling_kit/build_dataset.py clauses annotator_a.csv annotator_b.csv
```

The script prints inter-annotator clause F1 (structure: kind + parameter + comparator) and writes every clause where the
two annotations are not identical, including different values, to `data/disagreements_clauses.csv`.
Adjudicate those rows, fix annotator A's file, and re-run with only that file. The result is
`data/rase_clauses_test.json`. The experiment runner picks it up automatically as the held-out split.

## Part 2: drawings → expected status

1. **Get real plans.** Ask the Guntur or Vijayawada Municipal Corporation town-planning section, local
   architects, or faculty for approved residential plans in DXF/DWG format (export DWG to DXF in any CAD tool). Remove
   owner names and survey numbers before they enter the repository.
2. **For each drawing**, list every AP rule that could apply, measure the governing value yourself
   (the narrowest corridor, the smallest habitable room), and decide the status:
   - `PASS` / `FAIL` when the value is clear;
   - `NOT DETECTED` when the drawing does not show it (for example rain-water harvesting);
   - `NOT APPLICABLE` when the rule's conditions do not hold;
   - `NEEDS REVIEW` only if a human expert would also hesitate.
3. Fill in `templates/drawing_labels_template.csv`. `reference_value` is your own measurement; it is used to
   measure extraction error separately from rule logic.
4. Build the file:

```bash
python ../research/labelling_kit/build_dataset.py drawings annotator_a.csv annotator_b.csv
```

Cohen's kappa between annotators is printed; κ ≥ 0.8 is strong agreement. Put the DXF files in
`research/labelling_kit/data/drawings/` (keep them out of git if the owners object to publication).
The experiment runner then reports E2 on real plans, plus the mean absolute error between your
`reference_value` and the value the parser measured.

## Time budget (team of four)

| Week | Work |
|---|---|
| 1 | Collect 100 clauses and 20 plans; brief the annotators with this page |
| 2 | Double labelling |
| 3 | Adjudication; run `run_experiments.py`; update the paper tables |

## What the experiment script reports once your data is in place

Put the adjudicated drawing labels in `data/compliance_real_cases.json` (built by `build_dataset.py drawings`)
and the DXF files in `data/drawings/`, and the held-out clauses in `data/rase_clauses_test.json`. Then run
`python ../research/experiments/run_experiments.py` from `backend/`. Without any code change it adds:

- E1 on the held-out clauses (clause F1 and structural similarity with bootstrap 95 % intervals);
- E2 on real plans: agreement, Cohen's κ, the confusion matrix with NEEDS REVIEW kept separate, and Wilson 95 %
  intervals for the false PASS, unsafe PASS, false FAIL and abstention rates, plus measurement error (MAE) where a
  reference value was recorded;
- a SHA-256 fingerprint of every input file, so anyone can check that a rerun used the same data.

Keep drawings from the same project (or near-copies of one plan) on one side of the split only. Never tune the
parser or the rules on a drawing that is in the held-out set.
