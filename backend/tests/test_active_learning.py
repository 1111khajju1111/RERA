"""Progressive active learning (base paper Sec. III-C), confidence pools and document structure."""

from __future__ import annotations

import json
import random
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.rase_extraction import active_learning as AL
from app.rase_extraction.heuristic import extract
from app.rase_extraction.structure import parse_structure, to_bcrl_yaml_tree

BENCH = Path(__file__).resolve().parents[1] / "app" / "evaluation" / "benchmarks"


def _req(param, op, value, unit):
    return {"requirements": [{"id": "R1", "param": param, "op": op, "value": value, "unit": unit}],
            "applicability": [], "selection": [], "exceptions": [], "requirement_logic": "all"}


# --- learner --------------------------------------------------------------------------

def test_lexicon_learns_new_words_and_drops_ambiguous_ones():
    examples = [
        {"text": "The clear width of every passage shall not be less than 1.2 m.", "rase": _req("corridor_width_m", ">=", 1.2, "m")},
        {"text": "A front yard of not less than 6 m shall be provided.", "rase": _req("front_setback_m", ">=", 6, "m")},
        {"text": "A rear yard of minimum 2 m depth shall be kept open to sky.", "rase": _req("rear_setback_m", ">=", 2, "m")},
        # already handled by the built-in patterns: nothing to learn
        {"text": "The corridor shall not be less than 1.2 m wide.", "rase": _req("corridor_width_m", ">=", 1.2, "m")},
    ]
    lex = AL.learn_lexicon(examples)
    assert lex["passage"]["param"] == "corridor_width_m"
    assert lex["front"]["param"] == "front_setback_m" and lex["rear"]["param"] == "rear_setback_m"
    assert "yard" not in lex            # named two different quantities -> ambiguous, never guessed
    assert "corridor" not in lex        # built-in already knows it
    before = extract("A passage connecting the wards shall be at least 2.4 m wide.")["rase"]["requirements"]
    after = AL.extract_with_lexicon("A passage connecting the wards shall be at least 2.4 m wide.", lex)["rase"]["requirements"]
    assert before == [] and after[0]["param"] == "corridor_width_m" and after[0]["value"] == 2.4


def test_learned_words_never_override_built_in_patterns():
    lex = {"corridor": {"param": "front_setback_m", "unit": "m", "support": 9}}
    r = AL.extract_with_lexicon("The corridor shall not be less than 1.2 m wide.", lex)["rase"]["requirements"]
    assert r[0]["param"] == "corridor_width_m"


def test_only_approved_drafts_teach():
    class D:
        def __init__(self, status):
            self.status, self.id, self.source_text = status, uuid.uuid4(), "The passage shall be at least 1 m wide."
            self.rase_spec, self.original_rase = _req("corridor_width_m", ">=", 1, "m"), None
    ex = AL.examples_from_drafts([D("APPROVED"), D("REJECTED"), D("DRAFT")])
    assert len(ex) == 1


def test_confidence_pools():
    text = "The clear width of every passage shall not be less than 1.2 m."
    good = AL.confidence(text, _req("corridor_width_m", ">=", 1.2, "m"))
    assert good["pool"] == "HIGH" and good["score"] >= AL.HIGH_CONFIDENCE_THRESHOLD
    empty = AL.confidence(text, {"requirements": [], "applicability": [], "selection": [], "exceptions": []})
    assert empty["pool"] == "LOW" and empty["score"] <= 0.3
    invented = AL.confidence(text, _req("corridor_width_m", ">=", 1.5, "m"))
    assert invented["signals"]["grounded"] == 0 and invented["pool"] == "LOW"
    exc = AL.confidence("The corridor shall be at least 1 m wide, except in individual houses.", _req("corridor_width_m", ">=", 1, "m"))
    assert exc["signals"]["exceptions"] == 0 and any("exception" in r for r in exc["reasons"])
    disagree = AL.confidence(text, _req("corridor_width_m", ">=", 1.2, "m"), other=_req("front_setback_m", "<=", 1.2, "m"))
    assert disagree["signals"]["agreement"] < 1


def test_select_examples_prefers_similar_wording():
    bank = [{"text": "The passage shall be at least 1 m wide.", "rase": {}},
            {"text": "Plot coverage shall not exceed 50 percent.", "rase": {}}]
    got = AL.select_examples("Every passage leading to an exit shall be 1.2 m wide.", bank, k=1)
    assert got[0]["text"].startswith("The passage")


def test_learning_improves_held_out_phrasing_variants():
    recs = json.loads((BENCH / "rase_phrasing_variants.json").read_text())["records"]
    pool = [r for r in recs if r["split"] == "pool"]
    test = [r for r in recs if r["split"] == "test"]
    base = AL.evaluate_learner(test, {})["metrics"]["clause_f1"]
    lex = AL.learn_lexicon([{"text": r["text"], "rase": r["gold_rase"]} for r in pool])
    after = AL.evaluate_learner(test, lex)["metrics"]["clause_f1"]
    assert after > base + 0.3


def test_development_set_unchanged_without_lexicon():
    recs = json.loads((BENCH / "rase_extraction_reference.json").read_text())["records"]
    for r in recs:
        assert extract(r["text"]) == AL.extract_with_lexicon(r["text"], {})


def test_finetune_jsonl_format():
    rows = AL.finetune_jsonl_rows([{"text": "x shall be 1 m", "rase": _req("corridor_width_m", ">=", 1, "m")}], "SYS")
    roles = [m["role"] for m in rows[0]["messages"]]
    assert roles == ["system", "user", "assistant"] and json.loads(rows[0]["messages"][2]["content"])["requirements"]


# --- document structure ---------------------------------------------------------------

DOC = """Rule 4. Minimum sizes of rooms
(1) Habitable rooms.
(a) In dwelling units up to 50 sq.m, every habitable room shall have a minimum area of 7.5 sq.m.
(b) In dwelling units above 50 sq.m, every habitable room shall have a minimum area of 9.5 sq.m.
Rule 6. Corridors
The corridor shall not be less than 1.0 m wide.
Table-9 Staircases
Every staircase shall have treads of not less than 25 cm."""


def test_structure_paths_and_tables():
    s = parse_structure(DOC)
    assert s["has_structure"]
    paths = [c["path"] for c in s["clauses"]]
    assert paths == ["Rule 4 > (1) > (a)", "Rule 4 > (1) > (b)", "Rule 6", "Table 9"]
    assert s["clauses"][3]["kind"] == "table"
    assert parse_structure("The corridor shall be 1 m wide.")["has_structure"] is False


def test_bcrl_tree_groups_by_document_and_clause():
    tree = to_bcrl_yaml_tree([{"source_document": "AP 2017", "clause_ref": "Rule 6", "source_text": "t", "status": "DRAFT",
                               "rase_spec": _req("corridor_width_m", ">=", 1, "m")}])
    assert tree["documents"][0]["elements"][0]["clause"] == "Rule 6"


# --- API ------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc


def _auth(client, email=None):
    email = email or f"al_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/register", json={"email": email, "password": "EngineerPass123!", "full_name": "A L",
                                                 "organization": "Lab", "professional_role": "Architect"})
    if r.status_code == 409:
        r = client.post("/api/auth/login", json={"email": email, "password": "EngineerPass123!"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_active_learning_api_loop(client):
    user = _auth(client)
    admin = _auth(client, "admin_reviewer@example.com")
    # structured text -> automatic clause references and confidence on every draft
    drafts = client.post("/api/rule-studio/extract", headers=user, json={
        "text": DOC, "extractor": "heuristic", "state_code": "AP", "source_document": "AP Building Rules 2017"}).json()
    assert [d["clause_ref"] for d in drafts][:2] == ["Rule 4 > (1) > (a)", "Rule 4 > (1) > (b)"]
    assert all(d["confidence_pool"] in ("HIGH", "LOW") and d["original_rase"] == d["rase_spec"] for d in drafts)

    # a clause with a word the converter has never seen -> Low pool (fresh word per run)
    word = "".join(random.choice("bcdfghjklmnpqrstvwxz") for _ in range(7)) + "way"
    unk = client.post("/api/rule-studio/extract", headers=user, json={
        "text": f"A {word} connecting the wards shall be at least 2.4 m wide.", "extractor": "heuristic",
        "source_document": "Synthetic", "clause_ref": "X1", "state_code": "AP"}).json()[0]
    assert unk["confidence_pool"] == "LOW" and unk["rase_spec"]["requirements"] == []

    # expert corrects a similar draft and approves it -> it becomes a training example
    teach = client.post("/api/rule-studio/extract", headers=user, json={
        "text": f"The clear width of every {word} shall not be less than 1.2 m.", "extractor": "heuristic",
        "source_document": "Synthetic", "clause_ref": "X2", "state_code": "AP"}).json()[0]
    fixed = _req("corridor_width_m", ">=", 1.2, "m")
    patched = client.patch(f"/api/rule-studio/drafts/{teach['id']}", headers=user, json={"rase_spec": fixed}).json()
    assert patched["edited_by_expert"] is True and patched["original_rase"] != patched["rase_spec"]
    appr = {"rule_code": f"SYN-PASS-{uuid.uuid4().hex[:6]}", "name": "Passage width", "category": "Corridors"}
    assert client.post(f"/api/rule-studio/drafts/{teach['id']}/approve", headers=admin, json=appr).status_code == 200

    st = client.get("/api/rule-studio/active-learning", headers=user).json()
    assert st["approved_examples"] >= 1 and st["lexicon_size"] >= 1
    assert st["corrections"]["edited"] >= 1 and st["threshold"] == 0.7

    # only admins close a round; the round re-drafts untouched Low drafts with what was learned
    assert client.post("/api/rule-studio/active-learning/rounds", headers=user, json={}).status_code == 403
    rnd = client.post("/api/rule-studio/active-learning/rounds", headers=admin, json={"notes": "test"}).json()
    assert rnd["round"] >= 1 and rnd["redrafted"] >= 1
    assert "development" in rnd["metrics"] and "phrasing_variants_test" in rnd["metrics"]
    again = next(d for d in client.get("/api/rule-studio/drafts", headers=user).json() if d["id"] == unk["id"])
    assert again["rase_spec"]["requirements"][0]["param"] == "corridor_width_m"
    assert again["learning_round"] == rnd["round"] and again["confidence_pool"] == "HIGH"
    # the approved (and edited) draft was not touched
    kept = next(d for d in client.get("/api/rule-studio/drafts?status=APPROVED", headers=admin).json() if d["id"] == teach["id"])
    assert kept["rase_spec"] == fixed

    # review order and pool filter
    low = client.get("/api/rule-studio/drafts?order=low_first&pool=LOW", headers=user).json()
    assert all(d["confidence_pool"] == "LOW" for d in low)
    listed = client.get("/api/rule-studio/drafts?order=low_first", headers=user).json()
    statuses = [d["status"] == "DRAFT" for d in listed]
    assert statuses == sorted(statuses, reverse=True)  # drafts to review come before reviewed ones
    scores = [d["confidence"] for d in listed if d["confidence"] is not None and d["status"] == "DRAFT"]
    assert scores == sorted(scores)

    j = client.get("/api/rule-studio/active-learning/training-pairs.jsonl", headers=user)
    assert j.status_code == 200 and json.loads(j.text.splitlines()[0])["messages"][0]["role"] == "system"
    y = client.get("/api/rule-studio/export-document?status=ALL", headers=user)
    assert y.status_code == 200 and "documents:" in y.text and "Rule 4 > (1) > (a)" in y.text
    s = client.post("/api/rule-studio/structure", headers=user, json={"text": DOC}).json()
    assert s["has_structure"] and len(s["clauses"]) == 4
