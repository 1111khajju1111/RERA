"""Deterministic engine behaviour, India jurisdiction registry, coverage API and evaluation API."""

from __future__ import annotations

import io
import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.compliance.engine import evaluate_rule_spec
from app.core.units import convert
from app.jurisdictions.india import ALL_JURISDICTIONS, applicable_rule_set_keys, get_jurisdiction
from app.main import app


def _spec(**kw):
    base = {"rule_code": "T-1", "name": "t", "category": "c", "jurisdiction": "X", "rule_type": "numeric",
            "parameter_key": "corridor_width_m", "operator": ">=", "threshold_value": 1.2, "threshold_max": None,
            "unit": "m", "applicability_conditions": {}, "required_parameters": [], "version": "1",
            "verification_status": "VERIFIED", "source_document": "s", "clause_ref": "c", "regulation_level": 3}
    base.update(kw)
    return base


def _p(v, unit="m", conf=0.9, verified=False, conflict=False):
    return {"value": v, "unit": unit, "confidence": conf, "is_verified": verified, "conflict": conflict}


def test_units():
    assert convert(1200, "mm", "m") == pytest.approx(1.2)
    assert convert(10.7639, "sqft", "sqm") == pytest.approx(1.0, rel=1e-4)
    assert convert(1, "m", "sqm") is None
    assert convert(3, None, "m") == 3


@pytest.mark.parametrize("value,unit,expected", [
    (1.2, "m", "PASS"), (1.1999, "m", "FAIL"), (1200, "mm", "PASS"), (3.5, "ft", "FAIL"), (1.5, "sqm", "NEEDS REVIEW"),
])
def test_engine_boundaries_and_units(value, unit, expected):
    assert evaluate_rule_spec(_spec(), {"corridor_width_m": _p(value, unit)})["status"] == expected


def test_engine_missing_low_confidence_conflict():
    assert evaluate_rule_spec(_spec(), {})["status"] == "NOT DETECTED"
    assert evaluate_rule_spec(_spec(), {"corridor_width_m": _p(2.0, conf=0.3)})["status"] == "NEEDS REVIEW"
    assert evaluate_rule_spec(_spec(), {"corridor_width_m": _p(2.0, conf=0.3, verified=True)})["status"] == "PASS"
    assert evaluate_rule_spec(_spec(), {"corridor_width_m": _p(2.0, conflict=True)})["status"] == "NEEDS REVIEW"


def test_engine_applicability_and_evidence():
    spec = _spec(applicability_conditions={"all": [{"param": "road_width_m", "op": "between", "value": 9, "value_max": 12, "unit": "m"}]})
    assert evaluate_rule_spec(spec, {"corridor_width_m": _p(1.0), "road_width_m": _p(20)})["status"] == "NOT APPLICABLE"
    assert evaluate_rule_spec(spec, {"corridor_width_m": _p(1.0), "road_width_m": _p(10)})["status"] == "FAIL"
    assert evaluate_rule_spec(spec, {"corridor_width_m": _p(1.0)})["status"] == "NEEDS REVIEW"
    cat = _spec(applicability_conditions={"building_categories": ["Commercial"]})
    assert evaluate_rule_spec(cat, {"corridor_width_m": _p(1.0)}, {"building_category": "Residential"})["status"] == "NOT APPLICABLE"
    ev = _spec(rule_type="evidence", parameter_key="doc_ok", operator="is_true", threshold_value=1, unit="bool")
    assert evaluate_rule_spec(ev, {})["status"] == "NOT DETECTED"
    assert evaluate_rule_spec(ev, {"doc_ok": _p(True, "bool", 1.0, True)})["status"] == "PASS"
    assert evaluate_rule_spec(ev, {"doc_ok": _p(False, "bool", 1.0, True)})["status"] == "FAIL"


def test_engine_plain_explanations_present():
    r = evaluate_rule_spec(_spec(), {"corridor_width_m": _p(0.9)})
    assert r["status"] == "FAIL" and "does not pass" in r["plain_explanation"]


def test_registry_has_all_states_and_uts():
    states = [j for j in ALL_JURISDICTIONS if j.kind == "STATE"]
    uts = [j for j in ALL_JURISDICTIONS if j.kind == "UT"]
    assert len(states) == 28 and len(uts) == 8
    assert len({j.code for j in ALL_JURISDICTIONS}) == 36
    assert get_jurisdiction("IN-MH").name == "Maharashtra"
    assert get_jurisdiction("OR").name == "Odisha"  # legacy alias
    keys = applicable_rule_set_keys("MH", "Maharashtra-UDCPR", "Pune Municipal Corporation")
    assert keys[0] == "India-RERA-2016" and "Maharashtra-UDCPR" in keys and keys[-1].startswith("IN-MH-LA-")


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc


def _auth(client) -> dict:
    email = f"j_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/register", json={"email": email, "password": "EngineerPass123!", "full_name": "J T",
                                                 "organization": "Lab", "professional_role": "Architect"})
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_jurisdiction_api_and_coverage(client):
    r = client.get("/api/jurisdictions")
    assert r.status_code == 200
    data = r.json()
    assert data["total_states"] == 28 and data["total_union_territories"] == 8 and len(data["items"]) == 36
    by = {i["code"]: i for i in data["items"]}
    # starter rules exist but are not source-verified -> never reported as VERIFIED
    assert by["MH"]["coverage"]["status"] == "NEEDS REVIEW"
    assert by["TN"]["coverage"]["status"] == "NOT AVAILABLE"
    assert by["AP"]["coverage"]["status"] == "NEEDS REVIEW" and by["AP"]["coverage"]["state_rule_count"] >= 10
    assert client.get("/api/jurisdictions?q=pune").json()["items"][0]["code"] == "MH"


def test_project_in_state_without_rules_runs_safely(client):
    h = _auth(client)
    p = client.post("/api/projects", json={"name": "Chennai Villa", "state_code": "TN", "city": "Chennai",
                                           "local_authority": "Greater Chennai Corporation"}, headers=h)
    assert p.status_code == 201, p.text
    body = p.json()
    assert body["state_code"] == "TN" and body["jurisdiction"] == "IN-TN" and body["coverage_status"] == "NOT AVAILABLE"
    run = client.post(f"/api/compliance/project/{body['id']}/run?include_ai_explanations=false", headers=h).json()
    statuses = {f["rule_code"]: f["status"] for f in run["run"]["findings"]}
    # only the central RERA documentary rule applies; no Maharashtra rule leaks into Tamil Nadu
    assert set(statuses) == {"RERA-SEC4-AREA-01"}
    assert statuses["RERA-SEC4-AREA-01"] == "NOT DETECTED"
    assert client.post("/api/projects", json={"name": "Bad", "state_code": "ZZ"}, headers=h).status_code == 422


def test_unverified_rules_toggle(client):
    h = _auth(client)
    pid = client.post("/api/projects", json={"name": "Pune Plot", "state_code": "MH"}, headers=h).json()["id"]
    r1 = client.post(f"/api/compliance/project/{pid}/run?include_ai_explanations=false", headers=h).json()
    assert r1["run"]["total_rules"] > 1
    assert all(f["rule_verification_status"] for f in r1["run"]["findings"])
    s = client.patch(f"/api/projects/{pid}/settings", json={"include_unverified_rules": False}, headers=h)
    assert s.status_code == 200 and s.json()["include_unverified_rules"] is False
    r2 = client.post(f"/api/compliance/project/{pid}/run?include_ai_explanations=false", headers=h).json()
    assert r2["run"]["total_rules"] == 0  # no source-verified rules yet -> nothing is judged


def test_evaluation_api_end_to_end(client):
    h = _auth(client)
    other = _auth(client)
    rows = [{"id": f"s{i}", "y_true": "yes" if i % 3 else "no", "y_pred": "yes" if i % 2 else "no", "score": (i % 10) / 10}
            for i in range(30)]
    up = client.post("/api/evaluation/datasets", headers=h,
                     files={"file": ("d.json", json.dumps(rows).encode(), "application/json")},
                     data={"name": "Toy", "task_type": "classification", "is_synthetic": "true"})
    assert up.status_code == 201, up.text
    ds = up.json()
    vid = ds["latest_version"]["id"]
    assert ds["latest_version"]["quality_report"]["has_embedded_predictions"] is True
    assert client.get(f"/api/evaluation/datasets/{ds['id']}", headers=other).status_code == 403

    run = client.post("/api/evaluation/runs", headers=h, data={
        "dataset_version_id": vid, "system_name": "toy", "system_version": "1", "config_json": json.dumps({"positive_label": "yes"})})
    assert run.status_code == 201, run.text
    res = run.json()["result"]
    assert res["sample_count"] == 30 and res["config"]["positive_label"] == "yes"
    assert 0 <= res["metrics"]["accuracy"] <= 1

    # separate predictions file joined by id
    preds = "id,y_pred\n" + "\n".join(f"s{i},yes" for i in range(30))
    run2 = client.post("/api/evaluation/runs", headers=h, files={"predictions": ("p.csv", preds.encode(), "text/csv")},
                       data={"dataset_version_id": vid, "system_name": "always-yes", "system_version": "1",
                             "config_json": json.dumps({"positive_label": "yes"})})
    assert run2.status_code == 201
    assert run2.json()["result"]["metrics"]["recall"] == 1.0

    cmp_ = client.get(f"/api/evaluation/compare?run_ids={run.json()['id']},{run2.json()['id']}", headers=h)
    assert cmp_.status_code == 200 and any(r["metric"] == "accuracy" for r in cmp_.json()["rows"])

    split = client.post(f"/api/evaluation/datasets/{ds['id']}/versions/{vid}/split", headers=h,
                        json={"train": 0.6, "validation": 0.2, "test": 0.2, "seed": 1, "stratify_by": "y_true"})
    assert split.status_code == 201 and split.json()["version_number"] == 2
    assert set(split.json()["split_counts"]) == {"train", "validation", "test"}

    for fmt, ctype in (("json", "application/json"), ("csv", "text/csv"), ("pdf", "application/pdf")):
        ex = client.get(f"/api/evaluation/runs/{run.json()['id']}/export?format={fmt}", headers=h)
        assert ex.status_code == 200 and ex.headers["content-type"].startswith(ctype)
    assert client.get(f"/api/evaluation/runs/{run.json()['id']}", headers=other).status_code == 403

    bad = client.post("/api/evaluation/datasets", headers=h, files={"file": ("x.txt", b"hello", "text/plain")},
                      data={"name": "Bad", "task_type": "classification"})
    assert bad.status_code == 400


def test_live_evaluators_on_bundled_samples(client):
    h = _auth(client)
    inst = client.post("/api/evaluation/samples/install", headers=h).json()
    assert len(inst["created"]) == 8
    assert client.post("/api/evaluation/samples/install", headers=h).json()["created"] == []
    ds = {d["task_type"] + ":" + d["name"]: d for d in client.get("/api/evaluation/datasets", headers=h).json()}
    cad = next(d for k, d in ds.items() if k.startswith("cad_extraction"))
    r = client.post("/api/evaluation/runs/live", headers=h, json={"dataset_version_id": cad["latest_version"]["id"], "evaluator": "cad_extraction"})
    assert r.status_code == 201, r.text
    m = r.json()["result"]["metrics"]
    assert m["drawings_parsed"] == 12 and m["parameter_extraction_rate"] > 0.9
    assert r.json()["prediction_source"] == "live:cad_extraction"
    e2e = next(d for k, d in ds.items() if "end_to_end" in k)
    r2 = client.post("/api/evaluation/runs/live", headers=h, json={"dataset_version_id": e2e["latest_version"]["id"], "evaluator": "compliance_engine"})
    assert r2.status_code == 201 and r2.json()["result"]["metrics"]["false_pass"] == 0
    ap = next(d for k, d in ds.items() if "Andhra" in k)
    r_ap = client.post("/api/evaluation/runs/live", headers=h, json={"dataset_version_id": ap["latest_version"]["id"], "evaluator": "compliance_engine"})
    assert r_ap.status_code == 201, r_ap.text
    assert r_ap.json()["result"]["metrics"]["overall_agreement"] == 1.0 and r_ap.json()["result"]["sample_count"] == 36
    rag = next(d for k, d in ds.items() if k.startswith("retrieval"))
    r3 = client.post("/api/evaluation/runs/live", headers=h, json={"dataset_version_id": rag["latest_version"]["id"], "evaluator": "rag_retrieval"})
    assert r3.status_code == 201 and r3.json()["result"]["metrics"]["latency_mean_ms"] is not None
    wrong = client.post("/api/evaluation/runs/live", headers=h, json={"dataset_version_id": rag["latest_version"]["id"], "evaluator": "cad_extraction"})
    assert wrong.status_code == 422
