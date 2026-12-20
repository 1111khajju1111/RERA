"""IFC parsing on a real IFC4 file (generated with IfcOpenShell), malformed IFC handling, and GIS labelling."""

import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.api.gis_and_reports as gis_api
from app.cad.multi_format_parser import parse_ifc_file
from app.main import app

ROOT = Path(__file__).resolve().parents[2]
IFC = ROOT / "sample-data" / "sample_residence_synthetic.ifc"


@pytest.fixture(scope="module")
def ifc_file(tmp_path_factory):
    out = tmp_path_factory.mktemp("ifc") / "house.ifc"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_sample_ifc.py"), str(out)], check=True, capture_output=True)
    return out


def test_ifc_units_spaces_and_unsupported_entities(ifc_file):
    r = parse_ifc_file(ifc_file)
    assert r["summary"]["file_length_unit_in_metres"] == pytest.approx(0.001)   # file is in millimetres
    assert r["scale_to_meters"] == 1.0                                         # output already converted
    rooms = {x["name"]: x for x in r["rooms"]}
    assert rooms["Bedroom 1"]["area_sqm"] == pytest.approx(10.88, abs=0.01)
    assert rooms["Bedroom 2"]["width_m"] == pytest.approx(2.9, abs=0.005)
    assert rooms["Corridor"]["width_m"] == pytest.approx(0.95, abs=0.005)
    assert all(x["is_verified"] is False for x in r["rooms"])    # model data is not human-verified
    p = r["extracted_parameters"]
    assert p["corridor_width_m"]["value_numeric"] == pytest.approx(0.95, abs=0.005)
    assert p["min_habitable_room_area_sqm"]["value_numeric"] == pytest.approx(8.99, abs=0.01)
    assert p["corridor_width_m"]["provenance"]["source_entities"]
    door = next(o for o in r["detected_objects"] if o["object_type"] == "door")
    assert door["measurements"]["width_m"] == pytest.approx(0.9) and door["recognition_status"] == "EXTRACTED"
    assert "IfcRailing (1)" in r["unsupported_features"]
    assert r["summary"]["walls_count"] == 4 and r["summary"]["tessellated_meshes_count"] >= 4


def test_malformed_ifc_is_rejected_cleanly(tmp_path):
    bad = tmp_path / "bad.ifc"
    bad.write_text("ISO-10303-21;\nthis is not an ifc file\n")
    with pytest.raises(ValueError):
        parse_ifc_file(bad)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc


def _auth(client):
    r = client.post("/api/auth/register", json={"email": f"ig_{uuid.uuid4().hex[:8]}@example.com", "password": "EngineerPass123!",
                                                 "full_name": "IG", "organization": "Lab", "professional_role": "Architect"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_ifc_upload_feeds_the_rule_engine(client):
    h = _auth(client)
    pid = client.post("/api/projects", json={"name": "IFC House", "state_code": "AP", "city": "Guntur",
                                             "occupancy_type": "Individual residential"}, headers=h).json()["id"]
    with IFC.open("rb") as f:
        up = client.post(f"/api/uploads/project/{pid}", files={"file": (IFC.name, f, "application/octet-stream")},
                         data={"drawing_category": "floor_plan", "floor_label": "Ground Floor", "process_sync": "true"}, headers=h)
    assert up.status_code == 201, up.text
    files = client.get(f"/api/uploads/project/{pid}", headers=h).json()
    assert files[0]["processing_status"] != "FAILED", files[0].get("error_message")
    run = client.post(f"/api/compliance/project/{pid}/run?include_ai_explanations=false", headers=h).json()["run"]
    st = {f["rule_code"]: f["status"] for f in run["findings"]}
    assert st["AP-CORR-01"] == "FAIL"          # 0.95 m corridor < 1.0 m
    assert st["AP-STAIR-GEOM-01"] == "NOT DETECTED"


def test_gis_responses_are_labelled_and_state_specific(client, monkeypatch):
    monkeypatch.setattr(gis_api, "reverse_geocode", lambda lat, lon: {"display_name": "Guntur, Andhra Pradesh, India",
                                                                         "address": {"city": "Guntur", "state": "Andhra Pradesh", "country": "India"}})
    monkeypatch.setattr(gis_api, "fetch_nearby_osm_features", lambda lat, lon: {"available": False, "roads": [], "buildings": [], "water_bodies": []})
    h = _auth(client)
    pid = client.post("/api/projects", json={"name": "GIS", "state_code": "AP", "city": "Guntur"}, headers=h).json()["id"]
    r = client.post(f"/api/maps/project/{pid}/analyze", headers=h, json={"latitude": 16.3067, "longitude": 80.4365})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["official_gis_available"] is False and "not land ownership" in body["warning"]
    assert body["data_sources"][0]["authoritative"] is False
    links = [l["url"] for l in body["eligibility_result"]["source_links"]]
    assert "https://rera.ap.gov.in/" in links and not any("maharera" in u for u in links)
    assert client.post(f"/api/maps/project/{pid}/analyze", headers=h, json={}).status_code == 400
