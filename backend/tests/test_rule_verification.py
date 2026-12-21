"""A rule becomes VERIFIED only with traceable official evidence and a named reviewer."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.compliance import verification as V
from app.main import app

EXCERPT = "(6) The corridor in a residential building shall not be less than 1.20 m wide."


def _rule(**kw):
    base = dict(source_document="AP Building Rules 2017", source_organisation="MA&UD Dept, Govt of AP", clause_ref="Rule 6(6)",
                page_number=14, source_url="https://example.gov.in/go119.pdf", effective_date="2017-04-07", superseded_date=None,
                source_excerpt=EXCERPT, rule_type="numeric", threshold_value=1.2, threshold_max=None,
                rase_spec={"requirements": [{"id": "R1", "param": "corridor_width_m", "op": ">=", "value": 1.2, "unit": "m"}]})
    base.update(kw)
    return SimpleNamespace(**base)


REVIEW = {"reviewer_name": "Dr. A. Reviewer", "reviewer_qualification": "Associate Professor, Civil",
          "amendments_checked_through": "2026-12-01", "confirm_matches_official_text": True}


def test_complete_evidence_passes_checklist():
    assert V.failed(V.verification_checklist(_rule(), REVIEW)) == []


@pytest.mark.parametrize("field,value,key", [
    ("source_excerpt", None, "excerpt"), ("page_number", None, "page"), ("source_url", "", "official_copy"),
    ("effective_date", "April 2017", "effective_date"), ("superseded_date", "2020-01-01", "not_superseded"),
    ("source_organisation", None, "authority"),
])
def test_each_missing_item_blocks(field, value, key):
    keys = [c["key"] for c in V.failed(V.verification_checklist(_rule(**{field: value}), REVIEW))]
    assert key in keys


def test_number_cross_check_catches_wrong_threshold():
    bad = _rule(rase_spec={"requirements": [{"id": "R1", "param": "corridor_width_m", "op": ">=", "value": 1.5, "unit": "m"}]})
    miss = [c for c in V.failed(V.verification_checklist(bad, REVIEW)) if c["key"] == "numbers_match"]
    assert miss and "1.5" in miss[0]["detail"]


def test_uploaded_copy_counts_as_official_source_and_reviewer_items_required():
    r = _rule(source_url=None)
    assert "official_copy" not in [c["key"] for c in V.failed(V.verification_checklist(r, REVIEW, has_uploaded_source=True))]
    keys = [c["key"] for c in V.failed(V.verification_checklist(_rule(), {}))]
    assert {"reviewer", "amendments", "confirmation"} <= set(keys)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc


def _auth(client, email):
    r = client.post("/api/auth/register", json={"email": email, "password": "EngineerPass123!", "full_name": "R V",
                                                 "organization": "Lab", "professional_role": "Architect"})
    if r.status_code == 409:
        r = client.post("/api/auth/login", json={"email": email, "password": "EngineerPass123!"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_verification_api(client):
    admin = _auth(client, "admin_reviewer@example.com")
    user = _auth(client, f"rv_{uuid.uuid4().hex[:8]}@example.com")
    code = f"TEST-VER-{uuid.uuid4().hex[:6]}"
    base = {"rule_code": code, "name": "Corridor width (test)", "category": "Corridors", "jurisdiction": "TEST-ONLY",
            "parameter_key": "corridor_width_m", "operator": ">=", "threshold_value": 1.2, "unit": "m",
            "source_document": "AP Building Rules 2017", "clause_ref": "Rule 6(6)"}
    # cannot be born VERIFIED
    assert client.post("/api/rules", headers=admin, json={**base, "verification_status": "VERIFIED"}).status_code == 422
    rid = client.post("/api/rules", headers=admin, json=base).json()["id"]
    try:
        d = client.get(f"/api/rules/{rid}", headers=user).json()
        assert d["rule"]["verification_status"] == "NEEDS REVIEW" and d["evidence"]["done"] < d["evidence"]["total"]

        r = client.post(f"/api/rules/{rid}/verify", headers=admin, json=REVIEW)
        assert r.status_code == 422 and {m["key"] for m in r.json()["detail"]["missing"]} >= {"excerpt", "page", "official_copy"}
        assert client.patch(f"/api/rules/{rid}/evidence", headers=user, json={"page_number": 3}).status_code == 403

        ev = {"source_organisation": "MA&UD Dept, Govt of AP", "page_number": 14, "source_url": "https://example.gov.in/go119.pdf",
              "effective_date": "2017-04-07", "source_excerpt": EXCERPT.replace("1.20", "1.50")}
        client.patch(f"/api/rules/{rid}/evidence", headers=admin, json=ev)
        r = client.post(f"/api/rules/{rid}/verify", headers=admin, json=REVIEW)
        assert r.status_code == 422 and [m["key"] for m in r.json()["detail"]["missing"]] == ["numbers_match"]

        client.patch(f"/api/rules/{rid}/evidence", headers=admin, json={"source_excerpt": EXCERPT})
        assert client.post(f"/api/rules/{rid}/verify", headers=user, json=REVIEW).status_code == 403
        ok = client.post(f"/api/rules/{rid}/verify", headers=admin, json=REVIEW).json()
        assert ok["rule"]["verification_status"] == "VERIFIED"
        assert ok["rule"]["reviewer_metadata"]["reviewed_by"] == "Dr. A. Reviewer"
        assert any("Verified by" in v["change_note"] for v in ok["versions"])

        # changing evidence after verification withdraws it
        again = client.patch(f"/api/rules/{rid}/evidence", headers=admin, json={"page_number": 15}).json()
        assert again["rule"]["verification_status"] == "NEEDS REVIEW"
        client.patch(f"/api/rules/{rid}/evidence", headers=admin, json={"page_number": 14})
        client.post(f"/api/rules/{rid}/verify", headers=admin, json=REVIEW)
        un = client.post(f"/api/rules/{rid}/unverify", headers=admin, json={"reason": "Amendment found in 2025"}).json()
        assert un["rule"]["verification_status"] == "NEEDS REVIEW"

        audit = client.get("/api/rules/verification-audit", headers=user).json()
        assert any(r["rule_code"] == code for r in audit["rules"]) and "policy" in audit
        assert all(not w["missing"] == [] for w in audit["verified_without_full_evidence"])
    finally:
        from app.core.database import SessionLocal
        from app.models.compliance import ComplianceRule
        with SessionLocal() as db:
            row = db.get(ComplianceRule, uuid.UUID(rid))
            if row:
                db.delete(row)
                db.commit()
