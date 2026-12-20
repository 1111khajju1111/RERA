"""Security controls: rate limiting, report-run ownership, evaluation upload limits."""

from __future__ import annotations

import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.rate_limit import FixedWindowLimiter, RateLimitMiddleware
from app.main import app


def test_fixed_window_limiter():
    lim = FixedWindowLimiter()
    assert all(lim.hit("1.2.3.4", "auth", 3, now=100.0) for _ in range(3))
    assert lim.hit("1.2.3.4", "auth", 3, now=100.0) is False
    assert lim.hit("5.6.7.8", "auth", 3, now=100.0) is True  # other client unaffected
    assert lim.hit("1.2.3.4", "auth", 3, now=161.0) is True  # next window


def test_rate_limit_middleware_returns_429_for_auth_bursts():
    mini = FastAPI()
    mini.add_middleware(RateLimitMiddleware, enabled=True, default_per_minute=100, auth_per_minute=2)

    @mini.post("/api/auth/login")
    def login():
        return {"ok": True}

    c = TestClient(mini)
    codes = [c.post("/api/auth/login").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def _auth(client):
    email = f"s_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/register", json={"email": email, "password": "EngineerPass123!", "full_name": "S T",
                                                 "organization": "Lab", "professional_role": "Architect"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_report_cannot_use_another_projects_run():
    with TestClient(app) as client:
        a, b = _auth(client), _auth(client)
        pa = client.post("/api/projects", json={"name": "A project", "state_code": "MH"}, headers=a).json()["id"]
        pb = client.post("/api/projects", json={"name": "B project", "state_code": "MH"}, headers=b).json()["id"]
        run_a = client.post(f"/api/compliance/project/{pa}/run?include_ai_explanations=false", headers=a).json()["run"]["id"]
        resp = client.post(f"/api/reports/project/{pb}/generate", json={"report_format": "pdf", "run_id": run_a}, headers=b)
        assert resp.status_code == 404
