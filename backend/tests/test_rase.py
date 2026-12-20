"""RASE semantics, Andhra Pradesh rule pack, extraction metrics and the Rule Studio HITL flow."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.compliance.rase import evaluate_rase, legacy_to_rase, validate_rase
from app.main import app
from app.rase_extraction.heuristic import extract
from app.rase_extraction.metrics import clause_match, rase_extraction_metrics, structural_similarity, text_similarity

SAMPLE = Path(__file__).resolve().parents[2] / "sample-data" / "sample_noncompliant_residence.dxf"


def p(v, unit="m", conf=1.0, verified=True):
    return {"value": v, "unit": unit, "confidence": conf, "is_verified": verified, "conflict": False}


HAB = {
    "requirements": [
        {"id": "R1", "param": "min_habitable_room_area_sqm", "op": ">=", "value": 9.5, "unit": "sqm"},
        {"id": "R2", "param": "min_habitable_room_width_m", "op": ">=", "value": 2.4, "unit": "m"},
    ],
    "applicability": [{"id": "A1", "param": "dwelling_unit_area_sqm", "op": ">", "value": 50, "unit": "sqm"}],
    "selection": [],
    "exceptions": [{"id": "E1", "param": "context.occupancy_type", "op": "in", "value": ["Hotel"], "text": "hotels are exempt"}],
}


def test_rase_requirements_all_and_trace():
    ok = evaluate_rase(HAB, {"dwelling_unit_area_sqm": p(80, "sqm"), "min_habitable_room_area_sqm": p(10, "sqm"),
                             "min_habitable_room_width_m": p(2.5)}, {"occupancy_type": "Residential apartments"})
    assert ok["status"] == "PASS"
    assert [t["kind"] for t in ok["trace"]] == ["applicability", "exception", "requirement", "requirement"]
    bad = evaluate_rase(HAB, {"dwelling_unit_area_sqm": p(80, "sqm"), "min_habitable_room_area_sqm": p(10, "sqm"),
                              "min_habitable_room_width_m": p(2.2)}, {"occupancy_type": "Residential apartments"})
    assert bad["status"] == "FAIL" and "width" in bad["plain_explanation"]


def test_rase_not_applicable_exception_and_unknowns():
    small = evaluate_rase(HAB, {"dwelling_unit_area_sqm": p(40, "sqm")}, {"occupancy_type": "Residential apartments"})
    assert small["status"] == "NOT APPLICABLE"
    exempt = evaluate_rase(HAB, {"dwelling_unit_area_sqm": p(80, "sqm"), "min_habitable_room_area_sqm": p(5, "sqm"),
                                 "min_habitable_room_width_m": p(2)}, {"occupancy_type": "Hotel"})
    assert exempt["status"] == "NOT APPLICABLE" and "exception" in exempt["description"].lower()
    # failing requirement but the exception cannot be decided -> NEEDS REVIEW, never FAIL or PASS
    unk = evaluate_rase(HAB, {"dwelling_unit_area_sqm": p(80, "sqm"), "min_habitable_room_area_sqm": p(5, "sqm"),
                              "min_habitable_room_width_m": p(2)}, {})
    assert unk["status"] == "NEEDS REVIEW"
    # applicability unknown -> NEEDS REVIEW
    assert evaluate_rase(HAB, {}, {"occupancy_type": "Residential apartments"})["status"] == "NEEDS REVIEW"
    # one requirement definitely fails while another is missing -> FAIL
    part = evaluate_rase(HAB, {"dwelling_unit_area_sqm": p(80, "sqm"), "min_habitable_room_area_sqm": p(5, "sqm")},
                         {"occupancy_type": "Residential apartments"})
    assert part["status"] == "FAIL"
    # requirement missing only -> NOT DETECTED
    nd = evaluate_rase(HAB, {"dwelling_unit_area_sqm": p(80, "sqm")}, {"occupancy_type": "Residential apartments"})
    assert nd["status"] == "NOT DETECTED"


def test_rase_selection_any():
    rule = {"requirements": [{"id": "R1", "param": "corridor_width_m", "op": ">=", "value": 1.5, "unit": "m"}],
            "selection": [{"id": "S1", "param": "context.occupancy_type", "op": "in", "value": ["Hotel"]},
                          {"id": "S2", "param": "context.occupancy_type", "op": "in", "value": ["Educational"]}]}
    assert evaluate_rase(rule, {"corridor_width_m": p(1.2)}, {"occupancy_type": "Educational"})["status"] == "FAIL"
    assert evaluate_rase(rule, {"corridor_width_m": p(1.2)}, {"occupancy_type": "Individual residential"})["status"] == "NOT APPLICABLE"


def test_validate_and_legacy_conversion():
    assert validate_rase({"requirements": []})
    assert validate_rase({"requirements": [{"param": "x", "op": "~", "value": 1}]})
    assert not validate_rase(HAB)
    conv = legacy_to_rase({"parameter_key": "front_setback_m", "operator": ">=", "threshold_value": 4.5, "unit": "m",
                           "applicability_conditions": {"all": [{"param": "road_width_m", "op": "between", "value": 9, "value_max": 12}]}})
    assert conv["requirements"][0]["param"] == "front_setback_m" and conv["applicability"][0]["id"] == "A1"


def test_extraction_metrics_and_heuristic():
    gold = {"requirements": [{"id": "R1", "param": "corridor_width_m", "op": ">=", "value": 1.5, "unit": "m"}]}
    assert structural_similarity(gold, gold)["similarity"] == pytest.approx(1.0)
    assert text_similarity(gold, gold)["adjusted_accuracy"] == pytest.approx(1.0)
    wrong = {"requirements": [{"id": "R1", "param": "corridor_width_m", "op": ">=", "value": 1200, "unit": "mm"}]}
    m = clause_match(wrong, gold)
    assert m["tp"] == 1 and m["value_correct"] == 0  # 1200 mm = 1.2 m != 1.5 m
    same_in_mm = {"requirements": [{"id": "R1", "param": "corridor_width_m", "op": ">=", "value": 1500, "unit": "mm"}]}
    assert clause_match(same_in_mm, gold)["value_correct"] == 1
    out = extract("Every staircase shall have treads of not less than 25 cm and the riser shall not exceed 17.5 cm.")
    ops = {(c["param"], c["op"], c["value"]) for c in out["rase"]["requirements"]}
    assert ops == {("stair_tread_cm", ">=", 25.0), ("stair_riser_cm", "<=", 17.5)}
    res = rase_extraction_metrics([{"id": "x", "gold_rase": gold, "pred_rase": None}])
    assert res["metrics"]["clause_recall"] == 0.0


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc


def _auth(client, email=None):
    email = email or f"r_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/register", json={"email": email, "password": "EngineerPass123!", "full_name": "R T",
                                                 "organization": "Lab", "professional_role": "Architect"})
    if r.status_code == 409:
        r = client.post("/api/auth/login", json={"email": email, "password": "EngineerPass123!"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_andhra_pradesh_project_end_to_end(client):
    h = _auth(client)
    pid = client.post("/api/projects", json={"name": "Vijayawada House", "state_code": "AP", "city": "Vijayawada",
                                             "occupancy_type": "Individual residential"}, headers=h).json()["id"]
    with SAMPLE.open("rb") as f:
        up = client.post(f"/api/uploads/project/{pid}", files={"file": (SAMPLE.name, f, "application/dxf")},
                         data={"drawing_category": "floor_plan", "floor_label": "Ground Floor", "process_sync": "true"}, headers=h)
    assert up.status_code == 201
    for key, val, unit in (("building_height_m", 6.5, "m"), ("dwelling_unit_area_sqm", 140, "sqm")):
        r = client.post(f"/api/extraction/project/{pid}/parameters", headers=h,
                       json={"parameter_key": key, "value_numeric": val, "unit": unit, "is_verified": True})
        assert r.status_code in (200, 201), r.text
    run = client.post(f"/api/compliance/project/{pid}/run?include_ai_explanations=false", headers=h).json()["run"]
    st = {f["rule_code"]: f for f in run["findings"]}
    assert not any(c.startswith("UDCPR") for c in st)  # Maharashtra rules never apply in AP
    assert st["AP-STAIR-01"]["status"] == "PASS"          # 1.0 m stair, individual house, below 18 m
    assert st["AP-STAIR-02"]["status"] == "NOT APPLICABLE"
    assert st["AP-CORR-01"]["status"] == "FAIL"           # 0.9 m corridor < 1.0 m
    assert st["AP-HAB-01"]["status"] == "NOT APPLICABLE"  # dwelling is above 50 sq.m
    assert st["AP-HAB-02"]["status"] == "FAIL"            # 7.5 sq.m room < 9.5 sq.m
    assert st["AP-STAIR-GEOM-01"]["status"] == "NOT DETECTED"
    assert st["AP-RWH-01"]["status"] == "NOT DETECTED"
    assert st["AP-CORR-01"]["decision_trace"] and st["AP-CORR-01"]["rule_verification_status"] == "NEEDS REVIEW"


def test_rule_studio_hitl_flow(client):
    user = _auth(client)
    admin = _auth(client, "admin_reviewer@example.com")
    st = client.get("/api/rule-studio/status", headers=user).json()
    assert st["extractors"]["heuristic"]["available"] is True and st["is_admin"] is False
    drafts = client.post("/api/rule-studio/extract", headers=user, json={
        "text": "In educational buildings the corridor shall not be less than 1.50 m wide. Every staircase shall have treads of not less than 25 cm.",
        "extractor": "heuristic", "state_code": "AP"}).json()
    assert len(drafts) == 2 and drafts[0]["status"] == "DRAFT"
    d0 = drafts[0]
    test = client.post(f"/api/rule-studio/drafts/{d0['id']}/test", headers=user,
                       json={"parameters": {"corridor_width_m": {"value": 1.2, "unit": "m"}}, "context": {"occupancy_type": "Educational"}})
    assert test.status_code == 200 and test.json()["status"] == "FAIL"
    # normal users cannot approve; approval needs source metadata
    appr = {"rule_code": f"AP-TEST-{uuid.uuid4().hex[:6]}", "name": "Corridor in educational buildings", "category": "Corridors"}
    assert client.post(f"/api/rule-studio/drafts/{d0['id']}/approve", headers=user, json=appr).status_code == 403
    assert client.post(f"/api/rule-studio/drafts/{d0['id']}/approve", headers=admin, json=appr).status_code == 422
    client.patch(f"/api/rule-studio/drafts/{d0['id']}", headers=user, json={"review_notes": "checked"})
    from app.core.database import SessionLocal
    from app.models.compliance import RuleDraft
    db = SessionLocal()
    row = db.get(RuleDraft, uuid.UUID(d0["id"]))
    row.source_document, row.clause_ref = "AP Building Rules 2017", "Rule 6(15), Table-9"
    db.commit()
    db.close()
    ok = client.post(f"/api/rule-studio/drafts/{d0['id']}/approve", headers=admin, json=appr)
    assert ok.status_code == 200 and ok.json()["verification_status"] == "NEEDS REVIEW"
    rules = client.get("/api/rules?jurisdiction=IN-AP", headers=user).json()
    created = next(r for r in rules if r["rule_code"] == appr["rule_code"])
    assert created["rase_spec"]["requirements"][0]["param"] == "corridor_width_m"
    y = client.get(f"/api/rule-studio/drafts/{d0['id']}/export", headers=user)
    assert y.status_code == 200 and "rase:" in y.text
    other = _auth(client)
    assert client.get(f"/api/rule-studio/drafts/{drafts[1]['id']}/export", headers=other).status_code == 403
    # LLM extractor reports unavailability honestly when no key is configured
    llm = client.post("/api/rule-studio/extract", headers=user, json={"text": "The corridor shall be at least 1 m wide.", "extractor": "llm"})
    assert llm.status_code in (201, 422)


def test_rase_extraction_live_evaluator(client):
    h = _auth(client)
    client.post("/api/evaluation/samples/install", headers=h)
    ds = next(d for d in client.get("/api/evaluation/datasets", headers=h).json() if d["task_type"] == "rase_extraction")
    assert "rase_heuristic" in ds["live_evaluators"]
    r = client.post("/api/evaluation/runs/live", headers=h, json={"dataset_version_id": ds["latest_version"]["id"], "evaluator": "rase_heuristic"})
    assert r.status_code == 201, r.text
    m = r.json()["result"]["metrics"]
    assert m["clause_f1"] is not None and 0 <= m["structural_similarity"] <= 1
    assert any("DEVELOPMENT" in w for w in r.json()["result"]["warnings"])


# ---------------------------------------------------------------------------
# Research experiments stay true: AP cases agree, safety properties hold
# ---------------------------------------------------------------------------

def _runner():
    import importlib.util
    from pathlib import Path
    p = Path(__file__).resolve().parents[2] / "research" / "experiments" / "run_experiments.py"
    spec = importlib.util.spec_from_file_location("run_experiments", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_ap_case_set_and_engine_properties():
    R = _runner()
    e2 = R.e2_checking()
    assert e2["andhra_pradesh"]["n"] == 36 and e2["andhra_pradesh"]["mismatches"] == []
    assert e2["maharashtra_unit"]["mismatches"] == []
    assert e2["drawings_end_to_end"]["metrics"]["unsafe_pass"] == 0
    props = R.e3_properties()["checks"]
    for name, chk in props.items():
        assert chk["checked"] > 0, name
        assert chk["violations"] == [], (name, chk["violations"][:3])
