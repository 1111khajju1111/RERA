"""Report content: required sections, separation of automated vs reviewed, estimated vs verified,
report version, and no over-claiming language."""

import io
import re
import uuid
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pypdf import PdfReader

from app.main import app

SAMPLE = Path(__file__).resolve().parents[2] / "sample-data" / "sample_noncompliant_residence.dxf"
BANNED = [r"legally approved", r"(?<!not )certified", r"guaranteed compliant", r"approved for construction"]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc


@pytest.fixture(scope="module")
def reports(client):
    r = client.post("/api/auth/register", json={"email": f"rp_{uuid.uuid4().hex[:8]}@example.com", "password": "EngineerPass123!",
                                                 "full_name": "Report Reviewer", "organization": "Lab", "professional_role": "Architect"})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    pid = client.post("/api/projects", json={"name": "Report Quality", "state_code": "AP", "city": "Guntur",
                                             "occupancy_type": "Individual residential"}, headers=h).json()["id"]
    with SAMPLE.open("rb") as f:
        client.post(f"/api/uploads/project/{pid}", files={"file": (SAMPLE.name, f, "application/dxf")},
                    data={"drawing_category": "floor_plan", "floor_label": "Ground Floor", "process_sync": "true"}, headers=h)
    client.post(f"/api/compliance/project/{pid}/run?include_ai_explanations=false", headers=h)
    client.post(f"/api/reviews/project/{pid}/parameters", headers=h,
                json={"parameter_key": "corridor_width_m", "action": "CORRECTED", "value_numeric": 0.92, "unit": "m",
                      "note": "checked on sheet", "rerun": True})
    out = {}
    for fmt in ("pdf", "docx", "xlsx"):
        g = client.post(f"/api/reports/project/{pid}/generate", headers=h, json={"report_format": fmt})
        assert g.status_code in (200, 201), g.text
        out[fmt] = client.get(f"/api/reports/{g.json()['id']}/download", headers=h).content
    return out


def _pdf_text(b: bytes) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(b)).pages)


def test_pdf_sections_and_labels(reports):
    t = _pdf_text(reports["pdf"])
    flat = " ".join(t.split())
    for heading in ("Project and location", "Drawing details and extraction summary", "Compliance summary",
                    "Automated findings", "Human-reviewed findings", "Evidence", "Regulatory references",
                    "Unverified regulatory information", "Expert reviews", "Limitations"):
        assert heading in flat, heading
    assert "Report format v3.0" in flat
    assert "verified by reviewer" in flat and ("inferred" in flat or "estimated" in flat)
    assert "Report Reviewer" in flat and "CORRECTED" in flat
    assert "NOT statutory approval" in flat


def test_no_over_claiming_language(reports):
    texts = {"pdf": _pdf_text(reports["pdf"]),
             "docx": "\n".join(p.text for p in Document(io.BytesIO(reports["docx"])).paragraphs)}
    wb = load_workbook(io.BytesIO(reports["xlsx"]))
    texts["xlsx"] = " ".join(str(c.value) for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value is not None)
    for fmt, text in texts.items():
        low = " ".join(text.lower().split())
        for pat in BANNED:
            assert not re.search(pat, low), (fmt, pat)


def test_docx_and_xlsx_carry_the_same_structure(reports):
    paras = " ".join(p.text for p in Document(io.BytesIO(reports["docx"])).paragraphs)
    assert "Drawing details and extraction summary" in paras and "Expert reviews" in paras and "format v3.0" in paras
    wb = load_workbook(io.BytesIO(reports["xlsx"]))
    assert {"Findings", "Summary", "Measurements", "Expert Reviews", "Applied Rules"} <= set(wb.sheetnames)
    head = [c.value for c in wb["Findings"][1]]
    assert "Finding Type" in head and "Reasoning" in head
    bases = {r[3] for r in wb["Measurements"].iter_rows(min_row=2, values_only=True)}
    assert "verified by reviewer" in bases
