"""End-to-end API integration tests against PostgreSQL 17 for auth, CAD, compliance toggles, RAG, corrections, and reports."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "sample-data"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc


def _register_user(client: TestClient, email: str, password: str = "EngineerPass123!") -> dict:
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Test Architect",
            "organization": "RERA Audit Lab",
            "professional_role": "Principal Architect",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_auth_lifecycle_and_ownership(client: TestClient):
    email_a = f"arch_a_{uuid.uuid4().hex[:8]}@example.com"
    email_b = f"arch_b_{uuid.uuid4().hex[:8]}@example.com"

    user_a = _register_user(client, email_a)
    user_b = _register_user(client, email_b)

    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    # Invalid login rejected
    bad_login = client.post("/api/auth/login", json={"email": email_a, "password": "WrongPassword!"})
    assert bad_login.status_code == 401

    # Profile update works
    prof = client.patch("/api/users/me", json={"organization": "National Design Council"}, headers=headers_a)
    assert prof.status_code == 200
    assert prof.json()["organization"] == "National Design Council"

    # Profile picture upload (valid PNG), SVG rejection, retrieval, and removal
    import io
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(53, 106, 230)).save(buf, format="PNG")
    buf.seek(0)

    bad_svg = client.post(
        "/api/users/me/avatar",
        files={"file": ("evil.svg", b"<svg></svg>", "image/svg+xml")},
        headers=headers_a,
    )
    assert bad_svg.status_code == 400

    up_av = client.post(
        "/api/users/me/avatar",
        files={"file": ("avatar.png", buf, "image/png")},
        headers=headers_a,
    )
    assert up_av.status_code == 200
    assert up_av.json()["profile_image_url"].startswith("/api/users/me/avatar")

    get_av = client.get("/api/users/me/avatar", headers=headers_a)
    assert get_av.status_code == 200
    assert len(get_av.content) > 50

    del_av = client.delete("/api/users/me/avatar", headers=headers_a)
    assert del_av.status_code == 200
    assert del_av.json()["profile_image_url"] is None
    assert client.get("/api/users/me/avatar", headers=headers_a).status_code == 404

    # Create project as User A
    proj_resp = client.post(
        "/api/projects",
        json={"name": "Ownership Test Tower", "jurisdiction": "Maharashtra-UDCPR", "building_category": "Residential"},
        headers=headers_a,
    )
    assert proj_resp.status_code == 201
    proj_id = proj_resp.json()["id"]

    # User B must get 403 accessing User A's project and nested project resources
    assert client.get(f"/api/projects/{proj_id}", headers=headers_b).status_code == 403
    assert client.get(f"/api/drawings/project/{proj_id}", headers=headers_b).status_code == 403
    assert client.get(f"/api/compliance/project/{proj_id}/runs", headers=headers_b).status_code == 403
    assert client.get(f"/api/chat/project/{proj_id}/history", headers=headers_b).status_code == 403
    assert client.get(f"/api/reports/project/{proj_id}", headers=headers_b).status_code == 403
    assert client.get(f"/api/activity/project/{proj_id}", headers=headers_b).status_code == 403

    # Non-admin cannot upload regulatory documents
    reg_forb = client.post(
        "/api/regulations/upload",
        files={"file": ("reg.txt", b"Section 1: Test", "text/plain")},
        data={"title": "Test", "authority": "Auth", "jurisdiction": "Maharashtra-UDCPR"},
        headers=headers_a,
    )
    assert reg_forb.status_code == 403


def test_full_dxf_compliance_four_toggle_combinations_corrections_and_reports(client: TestClient):
    email = f"auditor_{uuid.uuid4().hex[:8]}@example.com"
    auth = _register_user(client, email)
    headers = {"Authorization": f"Bearer {auth['access_token']}"}

    # 1. Create Project
    proj_resp = client.post(
        "/api/projects",
        json={"name": "Exhibition Demo Residency", "jurisdiction": "Maharashtra-UDCPR", "building_category": "Residential"},
        headers=headers,
    )
    assert proj_resp.status_code == 201
    proj_id = proj_resp.json()["id"]

    # 2. Upload non-compliant DXF synchronously for test determinism
    dxf_path = SAMPLE_DIR / "sample_noncompliant_residence.dxf"
    with dxf_path.open("rb") as f:
        up_resp = client.post(
            f"/api/uploads/project/{proj_id}",
            files={"file": (dxf_path.name, f, "application/dxf")},
            data={"drawing_category": "floor_plan", "floor_label": "Ground Floor", "process_sync": "true"},
            headers=headers,
        )
    assert up_resp.status_code == 201, up_resp.text
    assert up_resp.json()["processing_status"] == "COMPLETED"

    # Inspect drawings & 3D scene
    drawings = client.get(f"/api/drawings/project/{proj_id}", headers=headers).json()
    assert len(drawings) == 1
    drawing_id = drawings[0]["id"]

    scene_resp = client.post(
        f"/api/drawings/{drawing_id}/3d-scene",
        json={"wall_height_m": 3.2, "slab_thickness_m": 0.15},
        headers=headers,
    )
    assert scene_resp.status_code == 200
    assert scene_resp.json()["parameters"]["height_is_estimated"] is False
    assert len(scene_resp.json()["walls"]) > 0

    # The front-setback rule only applies to plots on 9-12 m roads; supply the road width.
    site = client.put(f"/api/projects/{proj_id}/site", json={"road_width_m": 10.0}, headers=headers)
    assert site.status_code == 200, site.text

    # 3. Combination 1: Rule Engine ON + RAG ON
    run1 = client.post(f"/api/compliance/project/{proj_id}/run?include_ai_explanations=false", headers=headers)
    assert run1.status_code == 200
    r1_data = run1.json()
    assert r1_data["status"] == "COMPLETED"
    assert r1_data["rule_engine_enabled"] is True
    assert r1_data["rag_enabled"] is True
    assert r1_data["run"]["failed_count"] >= 4
    assert r1_data["run"]["not_detected_count"] >= 1  # building_height_m was not supplied -> NOT DETECTED!

    statuses = {f["rule_code"]: f["status"] for f in r1_data["run"]["findings"]}
    assert statuses["UDCPR-SB-FRONT-01"] == "FAIL"
    assert statuses["UDCPR-CORR-01"] == "FAIL"
    assert statuses["UDCPR-HEIGHT-01"] == "NOT DETECTED"

    # 4. Combination 2: Rule Engine ON + RAG OFF
    tog_rag_off = client.put(f"/api/projects/{proj_id}/settings/rag", json={"enabled": False}, headers=headers)
    assert tog_rag_off.status_code == 200
    assert tog_rag_off.json()["rag_enabled"] is False

    rag_disabled_search = client.post(
        "/api/rag/search",
        json={"query": "front setback", "project_id": proj_id},
        headers=headers,
    )
    assert rag_disabled_search.status_code == 200
    assert rag_disabled_search.json()["rag_enabled"] is False

    run2 = client.post(f"/api/compliance/project/{proj_id}/run?include_ai_explanations=false", headers=headers)
    assert run2.status_code == 200
    assert run2.json()["status"] == "COMPLETED"
    assert run2.json()["rag_enabled"] is False

    # 5. Combination 3: Rule Engine OFF + RAG ON
    client.put(f"/api/projects/{proj_id}/settings/rule-engine", json={"enabled": False}, headers=headers)
    client.put(f"/api/projects/{proj_id}/settings/rag", json={"enabled": True}, headers=headers)

    run3 = client.post(f"/api/compliance/project/{proj_id}/run", headers=headers)
    assert run3.status_code == 200
    assert run3.json()["status"] == "DISABLED"
    assert run3.json()["message"] == "Compliance Rule Engine is disabled."

    # Verify previous findings were preserved!
    runs_list = client.get(f"/api/compliance/project/{proj_id}/runs", headers=headers).json()
    assert len(runs_list) == 2

    # RAG works while Rule Engine is OFF
    rag_on_search = client.post(
        "/api/rag/search",
        json={"query": "Section 14 sanctioned plans", "project_id": proj_id},
        headers=headers,
    )
    assert rag_on_search.status_code == 200
    assert rag_on_search.json()["evidence_found"] is True

    # Unrelated RAG query must NOT invent clauses
    rag_none = client.post(
        "/api/rag/search",
        json={"query": "quantum submarine propulsion torque", "project_id": proj_id},
        headers=headers,
    )
    assert rag_none.status_code == 200
    assert rag_none.json()["evidence_found"] is False

    # 6. Combination 4: Rule Engine OFF + RAG OFF
    client.put(f"/api/projects/{proj_id}/settings/rag", json={"enabled": False}, headers=headers)
    run4 = client.post(f"/api/compliance/project/{proj_id}/run", headers=headers)
    assert run4.json()["status"] == "DISABLED"
    rag4 = client.post("/api/rag/search", json={"query": "setbacks", "project_id": proj_id}, headers=headers)
    assert rag4.json()["rag_enabled"] is False

    # Re-enable both
    client.patch(
        f"/api/projects/{proj_id}/settings",
        json={"rule_engine_enabled": True, "rag_enabled": True},
        headers=headers,
    )

    # 7. Automated Fault Correction + Accept + Undo
    corr_resp = client.post(f"/api/corrections/project/{proj_id}/generate", headers=headers)
    assert corr_resp.status_code == 200
    proposals = corr_resp.json()
    assert len(proposals) >= 3

    first_id = proposals[0]["id"]
    dec = client.post(f"/api/corrections/{first_id}/decide", json={"decision": "ACCEPTED"}, headers=headers)
    assert dec.status_code == 200
    assert dec.json()["status"] == "ACCEPTED"

    # Recheck must actually evaluate the accepted override and reduce failed_count
    recheck = client.post(f"/api/corrections/project/{proj_id}/recheck", headers=headers)
    assert recheck.status_code == 200
    assert recheck.json()["accepted_proposals_count"] == 1
    assert recheck.json()["failed_count"] < r1_data["run"]["failed_count"]

    undo = client.post(f"/api/corrections/project/{proj_id}/undo", headers=headers)
    assert undo.status_code == 200
    assert undo.json()["status"] == "PROPOSED"

    # 8. AI Assistant Chat + Citations + Groq Integration Verification
    chat = client.post(
        f"/api/chat/project/{proj_id}",
        json={"message": "Why did my front setback fail?"},
        headers=headers,
    )
    assert chat.status_code == 200
    chat_data = chat.json()
    assert chat_data["role"] == "assistant"
    assert chat_data["rag_used"] is True
    assert len(chat_data["citations_json"]) >= 1
    assert "authority" in chat_data["citations_json"][0]
    assert "clause" in chat_data["citations_json"][0]
    assert "page" in chat_data["citations_json"][0]

    # 9. Vastu Advisory
    vastu = client.post(
        f"/api/vastu/project/{proj_id}/analyze",
        json={"drawing_id": drawing_id, "north_angle_deg": 0.0},
        headers=headers,
    )
    assert vastu.status_code == 200
    assert len(vastu.json()["observations"]) > 0

    # 10. Report Generation (PDF, DOCX, XLSX) & Download
    for fmt in ("pdf", "docx", "xlsx"):
        rep = client.post(
            f"/api/reports/project/{proj_id}/generate",
            json={"report_format": fmt},
            headers=headers,
        )
        assert rep.status_code == 200
        dl = client.get(rep.json()["download_url"], headers=headers)
        assert dl.status_code == 200
        assert len(dl.content) > 500

    # 11. Dashboard & Analytics
    dash = client.get("/api/projects/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["total_projects"] >= 1

    ana = client.get(f"/api/analytics?project_id={proj_id}", headers=headers)
    assert ana.status_code == 200
    assert ana.json()["pass_rate_denominator"] > 0


def test_groq_chat_rag_on_off_and_history_continuity(client: TestClient, monkeypatch):
    import groq
    from app.core.config import get_settings

    captured_calls = []

    class FakeChoice:
        def __init__(self, content: str):
            self.message = type("Msg", (), {"content": content})()

    class FakeCompletions:
        def create(self, **kwargs):
            captured_calls.append(kwargs)
            return type("Resp", (), {"choices": [FakeChoice("Grounded synthesis from verified context.")]})()

    class FakeGroqClient:
        def __init__(self, api_key: str, **kwargs):  # real client also takes timeout / max_retries
            self.chat = type("Chat", (), {"completions": FakeCompletions()})()

    monkeypatch.setattr(groq, "Groq", FakeGroqClient)
    settings = get_settings()
    monkeypatch.setattr(settings, "groq_api_key", "gsk_test_mock_key_for_unit_test")

    email = f"groq_tester_{uuid.uuid4().hex[:8]}@example.com"
    auth = _register_user(client, email)
    headers = {"Authorization": f"Bearer {auth['access_token']}"}

    proj = client.post(
        "/api/projects",
        json={"name": "Groq RAG Check", "jurisdiction": "Maharashtra-UDCPR"},
        headers=headers,
    ).json()
    proj_id = proj["id"]

    # Turn 1 with RAG ON
    r1 = client.post(
        f"/api/chat/project/{proj_id}",
        json={"message": "What is the required front setback under UDCPR?"},
        headers=headers,
    )
    assert r1.status_code == 200
    assert r1.json()["rag_used"] is True
    assert r1.json()["model_used"] == settings.groq_model
    assert "<untrusted_regulatory_excerpt>" in captured_calls[-1]["messages"][-1]["content"]

    # Turn 2 with RAG OFF (must NOT retrieve passages, must keep Turn 1 in history)
    client.put(f"/api/projects/{proj_id}/settings/rag", json={"enabled": False}, headers=headers)
    r2 = client.post(
        f"/api/chat/project/{proj_id}",
        json={"message": "And what about side margin?"},
        headers=headers,
    )
    assert r2.status_code == 200
    assert r2.json()["rag_used"] is False
    assert r2.json()["citations_json"] == []
    assert "<untrusted_regulatory_excerpt>" not in captured_calls[-1]["messages"][-1]["content"]
    # Prior conversation turn included
    assert len(captured_calls[-1]["messages"]) >= 4
