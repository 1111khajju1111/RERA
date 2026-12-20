"""Expert review workflow: predictions are kept, corrections are audited, rules re-run,
and reviewed values can become a ground-truth dataset."""

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

SAMPLE = Path(__file__).resolve().parents[2] / "sample-data" / "sample_noncompliant_residence.dxf"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc


def _auth(client):
    r = client.post("/api/auth/register", json={"email": f"rv_{uuid.uuid4().hex[:8]}@example.com", "password": "EngineerPass123!",
                                                 "full_name": "Reviewer One", "organization": "Lab", "professional_role": "Architect"})
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _project(client, h):
    pid = client.post("/api/projects", json={"name": "Guntur Review", "state_code": "AP", "city": "Guntur",
                                             "occupancy_type": "Individual residential"}, headers=h).json()["id"]
    with SAMPLE.open("rb") as f:
        up = client.post(f"/api/uploads/project/{pid}", files={"file": (SAMPLE.name, f, "application/dxf")},
                         data={"drawing_category": "floor_plan", "floor_label": "Ground Floor", "process_sync": "true"}, headers=h)
    assert up.status_code == 201
    return pid


def _status(client, h, pid, code):
    run = client.post(f"/api/compliance/project/{pid}/run?include_ai_explanations=false", headers=h).json()["run"]
    return {f["rule_code"]: f for f in run["findings"]}[code]


def test_extraction_is_never_auto_verified_and_has_provenance(client):
    h = _auth(client)
    pid = _project(client, h)
    params = client.get(f"/api/extraction/project/{pid}/parameters", headers=h).json()
    auto = [p for p in params if p["source"] != "manual_engineer_input"]
    assert auto and not any(p["is_verified"] for p in auto)
    drawing = client.get(f"/api/drawings/project/{pid}", headers=h).json()[0]
    det = client.get(f"/api/drawings/{drawing['id']}/details", headers=h).json()
    by_key = {p["parameter_key"]: p for p in det["extracted_parameters"]}
    corr = by_key["corridor_width_m"]["provenance"]
    assert corr["basis"] in {"measured", "estimated"} and corr["layers"] and corr["extraction_method"]
    assert by_key["front_setback_m"]["provenance"]["basis"] == "inferred"
    assert by_key["front_setback_m"]["provenance"]["needs_verification"] is True


def test_parameter_correction_keeps_prediction_and_reruns_rules(client):
    h = _auth(client)
    pid = _project(client, h)
    assert _status(client, h, pid, "AP-CORR-01")["status"] == "FAIL"   # 0.9 m extracted

    r = client.post(f"/api/reviews/project/{pid}/parameters", headers=h,
                    json={"parameter_key": "corridor_width_m", "action": "CORRECTED", "value_numeric": 1.1, "unit": "m",
                          "note": "measured on site plan sheet A-101"})
    assert r.status_code == 201, r.text
    rev = r.json()
    assert rev["predicted_value"]["value"] == pytest.approx(0.9) and rev["expert_value"]["value"] == 1.1
    assert rev["reviewer_name"].startswith("Reviewer One <") and rev["action"] == "CORRECTED"
    assert {"rule_code": "AP-CORR-01", "before": "FAIL", "after": "PASS"} in rev["changed_findings"]

    # the system's own value is still stored, unchanged and unverified
    params = client.get(f"/api/extraction/project/{pid}/parameters", headers=h).json()
    auto = [p for p in params if p["parameter_key"] == "corridor_width_m" and p["source"] != "manual_engineer_input"]
    assert auto and auto[0]["value_numeric"] == pytest.approx(0.9) and auto[0]["is_verified"] is False

    # rejecting without a replacement can never produce PASS
    r2 = client.post(f"/api/reviews/project/{pid}/parameters", headers=h,
                     json={"parameter_key": "corridor_width_m", "action": "REJECTED", "note": "wrong room picked"})
    assert r2.status_code == 201
    assert _status(client, h, pid, "AP-CORR-01")["status"] in {"NEEDS REVIEW", "NOT DETECTED"}

    trail = client.get(f"/api/reviews/project/{pid}", headers=h).json()
    assert [t["action"] for t in trail[:2]] == ["REJECTED", "CORRECTED"]

    # bad requests
    assert client.post(f"/api/reviews/project/{pid}/parameters", headers=h,
                       json={"parameter_key": "corridor_width_m", "action": "CORRECTED"}).status_code == 422
    assert client.post(f"/api/reviews/project/{pid}/parameters", headers=h,
                       json={"parameter_key": "no_such_value", "action": "CONFIRMED"}).status_code == 422
    other = _auth(client)
    assert client.get(f"/api/reviews/project/{pid}", headers=other).status_code in (403, 404)


def test_object_review_preserves_original_prediction(client):
    h = _auth(client)
    pid = _project(client, h)
    drawing = client.get(f"/api/drawings/project/{pid}", headers=h).json()[0]
    det = client.get(f"/api/drawings/{drawing['id']}/details", headers=h).json()
    obj = next(o for o in det["detected_objects"] if o["object_type"] == "room")
    r = client.post(f"/api/reviews/objects/{obj['id']}", headers=h,
                    json={"action": "CORRECTED", "label": "Bedroom 2 (checked)", "measurements": {"width_m": 3.05}})
    assert r.status_code == 201, r.text
    rev = r.json()
    assert rev["predicted_value"]["label"] == obj["label"]
    assert rev["expert_value"]["measurements"]["width_m"] == 3.05
    # a second correction still compares against the ORIGINAL prediction
    r2 = client.post(f"/api/reviews/objects/{obj['id']}", headers=h, json={"action": "CORRECTED", "label": "Bedroom 2"})
    assert r2.json()["predicted_value"]["label"] == obj["label"]
    # the legacy PATCH endpoint is audited too
    obj2 = next(o for o in det["detected_objects"] if o["id"] != obj["id"])
    client.patch(f"/api/objects/{obj2['id']}", headers=h, json={"manually_verified": True})
    trail = client.get(f"/api/reviews/project/{pid}", headers=h).json()
    assert any(t["target_id"] == obj2["id"] for t in trail)
    other = _auth(client)
    assert client.post(f"/api/reviews/objects/{obj['id']}", headers=other, json={"action": "CONFIRMED"}).status_code == 403


def test_reviewed_values_export_as_ground_truth_dataset(client):
    h = _auth(client)
    pid = _project(client, h)
    assert client.post(f"/api/reviews/project/{pid}/ground-truth/dataset", headers=h).status_code == 422  # nothing reviewed
    client.post(f"/api/reviews/project/{pid}/parameters", headers=h,
                json={"parameter_key": "corridor_width_m", "action": "CORRECTED", "value_numeric": 0.95, "unit": "m", "rerun": False})
    client.post(f"/api/reviews/project/{pid}/parameters", headers=h,
                json={"parameter_key": "plot_area_sqm", "action": "CONFIRMED", "rerun": False})
    gt = client.get(f"/api/reviews/project/{pid}/ground-truth", headers=h).json()
    assert gt["record_count"] == 2
    corr = next(r for r in gt["records"] if r["parameter"] == "corridor_width_m")
    assert corr["y_true"] == 0.95 and corr["y_pred"] == pytest.approx(0.9)
    ds = client.post(f"/api/reviews/project/{pid}/ground-truth/dataset", headers=h)
    assert ds.status_code == 201, ds.text
    d = ds.json()
    assert d["task_type"] == "regression" and d["is_synthetic"] is False
    v = d["versions"][0] if "versions" in d else d["latest_version"]
    assert v["record_count"] == 2
    run = client.post("/api/evaluation/runs", headers=h, data={"dataset_version_id": v["id"], "system_name": "DXF parser",
                                                                  "system_version": "test"})
    assert run.status_code == 201, run.text
    assert run.json()["result"]["metrics"]["mae"] == pytest.approx(0.025, abs=1e-6)
