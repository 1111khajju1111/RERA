"""Leakage prevention, held-out labelling and dataset provenance."""

import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.evaluation import service as S
from app.main import app


def _cases(n_drawings=10, per=8):
    return [{"case_id": f"d{d}:r{r}", "drawing_file": f"plan_{d:02d}.dxf", "rule_code": "X",
             "expected_status": "PASS", "predicted_status": "PASS"} for d in range(n_drawings) for r in range(per)]


def test_group_split_keeps_each_drawing_in_one_split():
    out = S.assign_splits(_cases(), train=0.6, validation=0.2, test=0.2, seed=7, stratify_by=None)
    by_drawing = {}
    for r in out:
        by_drawing.setdefault(r["drawing_file"], set()).add(r["split"])
    assert all(len(s) == 1 for s in by_drawing.values())
    assert {"train", "test"} <= {r["split"] for r in out}
    assert S.quality_report("compliance", out)["group_leakage"] == 0
    # deterministic for a seed
    assert out == S.assign_splits(_cases(), train=0.6, validation=0.2, test=0.2, seed=7, stratify_by=None)


def test_row_split_leaks_and_is_reported():
    rows = S.assign_splits(_cases(), train=0.6, validation=0.2, test=0.2, seed=7, stratify_by=None, group_by=None)
    q = S.quality_report("compliance", rows)
    assert q["group_key"] == "drawing_file" and q["group_leakage"] > 0 and not q["ok"]
    assert any("Data leakage" in i for i in q["issues"])


def test_held_out_flag():
    assert S.is_held_out_test([{"split": "test"}, {"split": "test"}])
    assert not S.is_held_out_test([{"split": "test"}, {"split": "train"}])
    assert not S.is_held_out_test([{}]) and not S.is_held_out_test([])


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc


def test_runs_carry_held_out_status_and_provenance(client):
    r = client.post("/api/auth/register", json={"email": f"ei_{uuid.uuid4().hex[:8]}@example.com", "password": "EngineerPass123!",
                                                 "full_name": "E I", "organization": "Lab", "professional_role": "Architect"})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    recs = [{"id": str(i), "y_true": i % 2, "y_pred": (i // 3) % 2} for i in range(40)]
    ds = client.post("/api/evaluation/datasets", headers=h, data={"name": "Integrity", "task_type": "classification"},
                     files={"file": ("d.json", json.dumps(recs), "application/json")}).json()
    assert ds["provenance"]["complete"] is False and "licence" in ds["provenance"]["missing"]
    v1 = ds["latest_version"]["id"]
    sp = client.post(f"/api/evaluation/datasets/{ds['id']}/versions/{v1}/split", headers=h,
                     json={"train": 0.5, "validation": 0.25, "test": 0.25, "seed": 1}).json()
    v2 = sp["id"]
    all_rows = client.post("/api/evaluation/runs", headers=h, data={"dataset_version_id": v2, "system_name": "m", "system_version": "1"}).json()
    assert all_rows["is_held_out_test"] is False
    assert any(w.startswith("Not a held-out test result") for w in all_rows["result"]["warnings"])
    test_only = client.post("/api/evaluation/runs", headers=h,
                            data={"dataset_version_id": v2, "system_name": "m", "system_version": "1", "split": "test"}).json()
    assert test_only["is_held_out_test"] is True
    assert not any(w.startswith("Not a held-out") for w in test_only["result"]["warnings"])
    assert any("not expert-verified" in w for w in test_only["result"]["warnings"])
    lv = client.post(f"/api/evaluation/datasets/{ds['id']}/versions/{v2}/label-verification", headers=h,
                     json={"status": "EXPERT_VERIFIED", "verified_by": "Dr. A (Civil)", "method": "double-checked 40 labels"})
    assert lv.status_code == 200 and lv.json()["label_verification_status"] == "EXPERT_VERIFIED"
    again = client.post("/api/evaluation/runs", headers=h,
                        data={"dataset_version_id": v2, "system_name": "m", "system_version": "1", "split": "test"}).json()
    assert not any("not expert-verified" in w for w in again["result"]["warnings"])
    csv_text = client.get(f"/api/evaluation/runs/{again['id']}/export?format=csv", headers=h).text
    assert "is_held_out_test,True" in csv_text
