# How this project follows and extends the base paper

**Base paper:** D. Al-Turki, H. Hettiarachchi, M. M. Gaber, M. M. Abdelsamea, S. Basurra, S. Iranmanesh, H. Saadany
and E. Vakaj, "Human-in-the-Loop Learning With LLMs for Efficient RASE Tagging in Building Compliance Regulations",
*IEEE Access*, vol. 12, pp. 185291–185306, 2024, doi: 10.1109/ACCESS.2024.3512434.

**One-line summary for the review panel:** we apply the base paper's method to Indian regulations (AP Building
Rules 2017, RERA Act 2016), reproduce its human-in-the-loop learning cycle without paid fine-tuning, and complete
the stage it left as future work: checking the rules against real drawing measurements.

## Step by step

| Base paper | This project | Where |
|---|---|---|
| UK building regulations (Approved Documents) | Indian regulations: AP Building Rules 2017 pack, RERA Act 2016, all 36 States/UTs registered | `app/compliance/ap_rules.py`, `app/jurisdictions/` |
| Stage 1 of text-to-BCRL: regulation text arranged as nested YAML (sections, clauses, tables) | Document-structure parser for gazette layouts (`Rule 4`, `(1)`, `(a)`, `Table-9`); each draft gets its clause reference automatically; all rules export as one nested YAML | `app/rase_extraction/structure.py`, `GET /api/rule-studio/export-document` |
| Stage 2: RASE tagging (Requirement, Applicability, Selection, Exception) | Same four RASE parts, as JSON/YAML, validated against a schema | `app/compliance/rase.py` |
| GPT-4o few-shot converter | Groq LLM converter with schema validation, plus a transparent rule-based converter as a baseline | `app/rase_extraction/llm.py`, `heuristic.py` |
| GPT-4o fine-tuning | Not possible on Groq. Replaced by learning without changing weights (next row). Approved pairs export in the paper's fine-tuning format for teams that can fine-tune | `GET /api/rule-studio/active-learning/training-pairs.jsonl` |
| **Progressive active learning**: predict → High / Low pool at 70 % → expert corrects → add to training data → repeat | Same loop. Every draft gets a confidence and a pool (70 %). Approved rules teach the rule-based converter new words and are given to the LLM as retrieved examples. An admin closes each round; Low-pool drafts nobody has edited are drafted again with what was learned | `app/rase_extraction/active_learning.py`, `POST /api/rule-studio/active-learning/rounds`, Rule Studio → *4. Learn from reviews* |
| Confidence = accuracy against the reference YAML (only possible in an experiment) | Confidence estimated from the draft itself, because in use there is no reference: numbers grounded in the text, numbers left unused, exceptions not encoded, agreement between converters | `active_learning.confidence` |
| Expert reviews the **High** pool | Rule Studio lets the reviewer choose the order; default is **least sure first**, because experiment E4 shows it learns faster for the same effort | `GET /api/rule-studio/drafts?order=low_first` |
| Metrics: text similarity with chunk penalty, structural similarity via graph edit distance | Same two metrics, plus clause precision / recall / F1, value accuracy, exact-rule rate | `app/rase_extraction/metrics.py` |
| **Future work:** use the RASE tags to check designs | **Done:** DXF/IFC drawings → measurements with provenance → RASE engine with three-valued logic → PASS / FAIL / NEEDS REVIEW with a clause-by-clause trace → PDF/DOCX/XLSX report | `app/compliance/engine.py`, `app/cad/`, `app/reports/` |

## Results to quote (all synthetic; see `research/results/RESULTS.md`)

- E1: rule-based converter, development clauses: clause F1 0.944, structural similarity 0.904.
- E2: rule checking: 64/64 rule cases agree; 96 drawing cases, 91.7 % agreement, **0 unsafe passes**.
- E3: 281 safety property checks, 0 violations.
- E4: learning from approved rules raises clause F1 on unseen, differently worded clauses from 0.250 to 0.889.
  Least-sure-first review reaches 90 % of the final score in 3 rounds; the base paper's most-sure-first order needs 5.

## What still needs your team (the software cannot produce these)

1. Expert-checked AP clauses for a held-out test set (`research/labelling_kit`).
2. Real approved plans (DXF) to measure extraction and checking on real drawings.
3. A Groq key to run the LLM converter in E1 and E4.
4. A short user study with town-planning staff or architects.
