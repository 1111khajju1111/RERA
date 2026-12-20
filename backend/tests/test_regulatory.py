"""Regulatory coverage matrix, official sources, wording, and context-dependent thresholds."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.compliance.engine import evaluate_rule_spec
from app.jurisdictions.coverage import NO_VERIFIED_RULES
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc


def _auth(client):
    r = client.post("/api/auth/register", json={"email": f"rg_{uuid.uuid4().hex[:8]}@example.com", "password": "EngineerPass123!",
                                                 "full_name": "Reg Tester", "organization": "Lab", "professional_role": "Architect"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_coverage_matrix_and_wording(client):
    items = {j["code"]: j for j in client.get("/api/jurisdictions").json()["items"]}
    assert len(items) == 36
    for code in ("TN", "LD", "DL"):
        cov = items[code]["coverage"]
        assert cov["status"] == "NOT AVAILABLE" and cov["plain_message"].startswith(NO_VERIFIED_RULES)
    ap = items["AP"]["coverage"]
    assert ap["status_label"] == "NEEDS HUMAN REVIEW" and ap["plain_message"].startswith(NO_VERIFIED_RULES)
    layers = {l["key"]: l for l in ap["matrix"]["layers"]}
    assert len(layers) == 10 and layers["state_building"]["rule_count"] >= 10
    assert layers["fire"]["status"] == "NOT AVAILABLE" and layers["accessibility"]["status"] == "NOT AVAILABLE"
    assert ap["matrix"]["rera_official_source"]["source"]["url"] == "https://rera.ap.gov.in/"
    ts = items["TS"]["coverage"]
    ts_layers = {l["key"]: l for l in ts["matrix"]["layers"]}
    assert ts["state_rule_count"] == 0 and ts_layers["state_building"]["status"] == "NOT VERIFIED"   # source known, nothing encoded
    assert ts_layers["state_building"]["source"]["url"].startswith("https://buildnow.telangana.gov.in")
    assert items["TN"]["coverage"]["matrix"]["rera_official_source"]["status"] == "NOT AVAILABLE"
    # every official URL is a government site
    for j in items.values():
        src = j["coverage"]["matrix"]["rera_official_source"]["source"]
        if src:
            assert ".gov.in" in src["url"]


FSI = {"rule_code": "UDCPR-FSI-01", "name": "FSI", "jurisdiction": "Maharashtra-UDCPR", "rule_type": "numeric",
       "parameter_key": "far_fsi", "operator": "<=", "threshold_value": 1.1, "threshold_max": None, "unit": "ratio",
       "applicability_conditions": {"context_dependent": {"depends_on": ["road width", "zone"]}}, "version": "1.1",
       "verification_status": "NEEDS REVIEW", "source_document": "UDCPR", "clause_ref": "6.1.1"}


def test_context_dependent_threshold_needs_confirmation():
    p = {"far_fsi": {"value": 1.35, "unit": "ratio", "confidence": 0.9, "is_verified": False, "conflict": False}}
    unconfirmed = evaluate_rule_spec(FSI, p, {"building_category": "Residential"})
    assert unconfirmed["status"] == "NEEDS REVIEW" and unconfirmed["would_be_status"] == "FAIL"
    assert "road width" in unconfirmed["plain_explanation"]
    assert unconfirmed["trace"][-1]["id"] == "A-ctx" and unconfirmed["trace"][-1]["result"] is None
    confirmed = evaluate_rule_spec(FSI, p, {"building_category": "Residential", "confirmed_thresholds": ["UDCPR-FSI-01"]})
    assert confirmed["status"] == "FAIL" and confirmed["trace"][-1]["result"] is True
    # missing values are unaffected: still NOT DETECTED, never PASS
    assert evaluate_rule_spec(FSI, {}, {})["status"] == "NOT DETECTED"


def test_threshold_confirmation_api(client):
    h = _auth(client)
    pid = client.post("/api/projects", json={"name": "Pune Plot", "state_code": "MH", "city": "Pune"}, headers=h).json()["id"]
    client.post(f"/api/extraction/project/{pid}/parameters", headers=h,
                json={"parameter_key": "ground_coverage_pct", "value_numeric": 62.0, "unit": "%", "is_verified": True})
    run = client.post(f"/api/compliance/project/{pid}/run?include_ai_explanations=false", headers=h).json()["run"]
    cov = {f["rule_code"]: f for f in run["findings"]}["UDCPR-COV-01"]
    assert cov["status"] == "NEEDS REVIEW"
    # confirming needs a reason, and only context-dependent rules can be confirmed
    assert client.post(f"/api/reviews/project/{pid}/thresholds", headers=h,
                       json={"rule_code": "UDCPR-COV-01", "action": "CONFIRMED"}).status_code == 422
    assert client.post(f"/api/reviews/project/{pid}/thresholds", headers=h,
                       json={"rule_code": "UDCPR-CORR-01", "action": "CONFIRMED", "note": "x"}).status_code == 422
    r = client.post(f"/api/reviews/project/{pid}/thresholds", headers=h,
                    json={"rule_code": "UDCPR-COV-01", "action": "CONFIRMED", "note": "plot 400 sq.m in a residential zone; table row checked"})
    assert r.status_code == 201, r.text
    assert {"rule_code": "UDCPR-COV-01", "before": "NEEDS REVIEW", "after": "FAIL"} in r.json()["changed_findings"]
    # withdrawing the confirmation reverts to NEEDS REVIEW
    r2 = client.post(f"/api/reviews/project/{pid}/thresholds", headers=h, json={"rule_code": "UDCPR-COV-01", "action": "REJECTED"})
    assert {"rule_code": "UDCPR-COV-01", "before": "FAIL", "after": "NEEDS REVIEW"} in r2.json()["changed_findings"]


def test_rule_records_carry_source_metadata(client):
    h = _auth(client)
    rules = {r["rule_code"]: r for r in client.get("/api/rules", headers=h).json()}
    ap = rules["AP-CORR-01"]
    assert ap["source_document_version"] and ap["effective_date"] == "2017-03-28" and ap["clause_ref"]
    assert rules["UDCPR-FSI-01"]["applicability_conditions"]["context_dependent"]["depends_on"]
