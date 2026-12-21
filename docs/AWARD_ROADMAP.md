# Roadmap to the best-project award

Past branch winners had three things in common: a clear real-world problem, a working system people
could watch, and proof (results, a paper or a certificate) beyond the demo. The software now covers the
first two. What remains is **evidence that only your team can collect**: real plans, expert labels and real
users. The software cannot produce those.

## Where the project stands

| A jury will ask | What you can show today |
|---|---|
| What is new compared with the base paper? | The base paper extracts RASE tags with LLMs and stops. We follow its method on Indian rules, reproduce its human-in-the-loop learning cycle without paid fine-tuning (E4), and **execute** RASE rules on drawings, with a safety guarantee (missing or doubtful data never passes) and a trace for every verdict. |
| Does it work? | A live demo on an Andhra Pradesh project; 49 backend tests and 2 new end-to-end tests; experiments E1–E3 with zero unsafe passes and zero property violations |
| Why trust it? | Every verdict shows which clause decided it, the measured value, the required value and the gazette reference; the AI explains but cannot change a verdict |
| Is it local? | Andhra Pradesh Building Rules 2017 encoded; Guntur, Vijayawada, Visakhapatnam, Tirupati and Amaravati in the selector |
| What are its limits? | Stated openly: synthetic drawings, author-written test cases, AP rules not yet checked against amendments |

## The plan

### Weeks 1–3: real ground truth (the most important step)

1. Follow `research/labelling_kit/README.md`: 60–100 AP clauses and about 20 real approved plans.
2. For plans, ask your guide to write a letter to the Guntur Municipal Corporation town-planning section or to
   a few local architects. Remove owner details from every plan.
3. Ask a Civil-department faculty member to adjudicate the labels and to sign `data/ANNOTATORS.md`.
4. Run `python research/experiments/run_experiments.py`. The held-out and real-plan rows fill in automatically.

### Week 3: LLM baselines

Put a Groq key in `backend/.env` (the free tier is enough for a few hundred calls) and run the experiments again.
This gives you the comparison the jury will want: **LLM converter vs rule-based converter**, and **LLM-as-judge vs
the RASE engine**, especially on unsafe passes.

### Week 4: a small user study

Five to eight people (town-planning staff, practising architects, final-year civil students). Give each one
two plans:

- Scrutinise plan A by hand against a printed rule list; scrutinise plan B with the tool. Swap the order for half
  of the participants.
- Measure the time taken and the number of violations found; then ask three questions on a 1–5 scale ("I understood why each
  result was given", "I would trust this as a first check", "I could add a rule myself in Rule Studio").

Even eight people give you a real result table and quotes for the presentation.

### Weeks 5–6: paper and certificate

- Finish `research/paper/paper_draft.md` with the new numbers and work through its checklist.
- Submit to a student or national conference whose deadline falls before your final review; ask your guide which ones
  the department recognises. A paper acceptance or presentation certificate counts heavily with juries.
- If time allows, enter the project in a college-level or State-level project expo for a second certificate.

### Weeks 7–8: presentation

- A 3-minute demo video (screen recording) as a backup in case the network or laptop fails.
- One A1 poster: problem → RASE → trace screenshot → results table → user-study quote.
- Rehearse the demo below until it takes under five minutes.

## The five-minute demo

1. **Problem (30 s):** "A town-planning officer checks every plan by hand against hundreds of clauses. Errors and delays are common."
2. **Create a project (45 s):** choose Andhra Pradesh, Guntur, individual residential. Point out the coverage note that
   says the rules are not yet verified: the system is honest about what it knows.
3. **Run the check (60 s):** upload the sample DXF on **Drawings** (keep it ready in a folder), supply the height and
   dwelling area, run. The audit guide on the right shows each step. Open **Why this result?** on
   AP-CORR-01: "Applies because it is an individual residence. Requires 1.0 m. Measured 0.9 m. Fails. Source: Table-9."
4. **Safety (30 s):** show a NOT DETECTED finding: "If we cannot measure something, we never say PASS."
5. **Rule Studio (60 s):** paste a new clause, convert it, fix one value, test it, show the trace, explain admin approval.
   Then scroll to **4. Learn from reviews**: show the learned words and the accuracy chart, and say in one line how this
   is the base paper's progressive active learning without fine-tuning ([BASE_PAPER_ALIGNMENT.md](BASE_PAPER_ALIGNMENT.md)).
   Then open **Rule Register**: show a rule beside its official text and the checklist, and say "no rule is marked
   verified until a named reviewer confirms it against the gazette; today none is, and the screen says so".
6. **Evidence (60 s):** the results table (E1–E4 with 95% intervals, the user study) and the paper.
7. **Close (15 s):** "We continued the base paper's future work: from reading rules to checking buildings, explainably."

## Questions to prepare for

- *"Why not let ChatGPT decide?"* Show the LLM-as-judge row and its unsafe passes, plus the fact that it cannot
  produce a trace. The LLM is used where it helps: drafting rules, which a person then reviews.
- *"Your test cases were written by you."* Correct; that is why you built the labelling kit and the real-plan set. Show its numbers.
- *"Is this legally valid?"* No. It is decision support for a first check, and every rule stays NEEDS REVIEW until
  someone checks it against the gazette.
- *"What about DWG files?"* Export to DXF; direct DWG reading needs a licensed library.
- *"What did you build yourselves?"* Know the RASE engine (`rase.py`), the trace and Rule Studio well enough to explain them on a whiteboard.

## Team split (four people)

| Person | Owns |
|---|---|
| 1 | Clause collection and labelling, adjudication logistics |
| 2 | Real plans, DXF clean-up, drawing labels |
| 3 | User study, poster, demo video |
| 4 | Experiments, paper, rehearsals |

Everyone must be able to run the demo and explain the RASE engine. Juries question every member, not only the leader.
