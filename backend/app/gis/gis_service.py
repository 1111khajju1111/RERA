"""GIS geocoding, metric-to-WGS84 georeferencing, OSM feature lookup, and preliminary site eligibility."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.config import get_settings


def geocode_address(address: str) -> Optional[Dict[str, Any]]:
    """Geocode an address via OpenStreetMap Nominatim (or configured provider)."""
    settings = get_settings()
    try:
        resp = httpx.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": address, "format": "jsonv2", "addressdetails": 1, "limit": 1},
            headers={"User-Agent": settings.geocoding_user_agent},
            timeout=10.0,
        )
        resp.raise_for_status()
        items = resp.json()
        if not items:
            return None
        top = items[0]
        return {
            "latitude": float(top["lat"]),
            "longitude": float(top["lon"]),
            "display_name": top.get("display_name"),
            "address_details": top.get("address", {}),
            "provider": "openstreetmap_nominatim",
        }
    except Exception:
        return None


def reverse_geocode(lat: float, lon: float) -> Optional[Dict[str, Any]]:
    """Reverse geocode coordinates to administrative context via Nominatim."""
    settings = get_settings()
    try:
        resp = httpx.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "jsonv2", "addressdetails": 1},
            headers={"User-Agent": settings.geocoding_user_agent},
            timeout=10.0,
        )
        resp.raise_for_status()
        data = resp.json()
        return {
            "display_name": data.get("display_name"),
            "address_details": data.get("address", {}),
            "provider": "openstreetmap_nominatim",
        }
    except Exception:
        return None


def fetch_nearby_osm_features(lat: float, lon: float, radius_m: int = 250) -> Dict[str, Any]:
    """Query Overpass API for nearby roads, buildings, and water bodies around site."""
    query = f"""
    [out:json][timeout:10];
    (
      way(around:{radius_m},{lat},{lon})["highway"];
      way(around:{radius_m},{lat},{lon})["building"];
      way(around:{radius_m},{lat},{lon})["waterway"];
      way(around:{radius_m},{lat},{lon})["natural"="water"];
    );
    out body geom 40;
    """
    try:
        resp = httpx.post(
            "https://overpass-api.de/api/interpreter",
            data={"data": query},
            timeout=12.0,
        )
        resp.raise_for_status()
        elements = resp.json().get("elements", [])
        roads = []
        buildings = []
        water = []
        for el in elements:
            tags = el.get("tags", {})
            geom = [[pt["lon"], pt["lat"]] for pt in el.get("geometry", []) if "lon" in pt and "lat" in pt]
            if not geom:
                continue
            if "highway" in tags:
                roads.append({"name": tags.get("name", tags["highway"]), "type": tags["highway"], "coords": geom})
            elif "building" in tags:
                buildings.append({"name": tags.get("name", "Building"), "coords": geom})
            elif "waterway" in tags or tags.get("natural") == "water":
                water.append({"name": tags.get("name", "Water Body"), "coords": geom})
        return {
            "available": True,
            "source": "OpenStreetMap Overpass API",
            "roads_count": len(roads),
            "buildings_count": len(buildings),
            "water_bodies_count": len(water),
            "roads": roads[:15],
            "buildings": buildings[:15],
            "water_bodies": water[:10],
        }
    except Exception as exc:
        return {
            "available": False,
            "source": "OpenStreetMap Overpass API",
            "error": f"Nearby OSM feature lookup unavailable: {exc}",
            "roads": [],
            "buildings": [],
            "water_bodies": [],
        }


def transform_local_footprint_to_geojson(
    *,
    points_local_m: List[List[float]],
    anchor_lat: float,
    anchor_lon: float,
    rotation_deg: float = 0.0,
    scale_factor: float = 1.0,
    offset_x_m: float = 0.0,
    offset_y_m: float = 0.0,
) -> Dict[str, Any]:
    """Convert calibrated local CAD coordinates (meters) to WGS84 GeoJSON polygon via tangent-plane transform."""
    if not points_local_m:
        return {"type": "FeatureCollection", "features": []}

    cx = sum(p[0] for p in points_local_m) / len(points_local_m)
    cy = sum(p[1] for p in points_local_m) / len(points_local_m)

    rad = math.radians(rotation_deg)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)

    meters_per_deg_lat = 111320.0
    meters_per_deg_lon = max(1.0, 111320.0 * math.cos(math.radians(anchor_lat)))

    ring: List[List[float]] = []
    for px, py in points_local_m:
        lx = (px - cx) * scale_factor
        ly = (py - cy) * scale_factor
        rx = lx * cos_a - ly * sin_a + offset_x_m
        ry = lx * sin_a + ly * cos_a + offset_y_m
        lon = anchor_lon + (rx / meters_per_deg_lon)
        lat = anchor_lat + (ry / meters_per_deg_lat)
        ring.append([round(lon, 7), round(lat, 7)])

    if ring and ring[0] != ring[-1]:
        ring.append(ring[0])

    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"kind": "proposed_building_footprint"},
                "geometry": {"type": "Polygon", "coordinates": [ring]},
            }
        ],
    }


GIS_DATA_SOURCES = [
    {"name": "OpenStreetMap: Nominatim geocoder, Overpass features and map tiles", "licence": "ODbL 1.0",
     "authoritative": False, "note": "Community-maintained data; positions, roads and buildings can be missing, wrong or out of date."},
]
NO_OFFICIAL_GIS_WARNING = ("No authoritative local GIS data (cadastral survey, master-plan zoning) is connected for this location. "
                           "The map, footprint overlay and nearby features are preliminary: they are not land ownership, "
                           "zoning or title verification.")


def _rera_link(state_code: Optional[str]) -> List[Dict[str, str]]:
    from app.jurisdictions.sources import sources_for

    portal = sources_for(state_code).get("rera_portal")
    return [{"label": f"{portal['title']} (official portal)", "url": portal["url"]}] if portal else []


def build_preliminary_eligibility(
    *,
    lat: float,
    lon: float,
    reverse_info: Optional[Dict[str, Any]],
    nearby_osm: Dict[str, Any],
    jurisdiction: str,
    state_code: Optional[str] = None,
) -> Dict[str, Any]:
    """Assemble honest preliminary planning-authority context without claiming statutory approval."""
    addr = (reverse_info or {}).get("address_details", {})
    city = addr.get("city") or addr.get("town") or addr.get("county") or addr.get("state_district")
    state = addr.get("state")
    country = addr.get("country")

    authority = "Local Municipal Planning Authority (Unverified - Confirm with Competent Authority)"
    if state and "maharashtra" in state.lower():
        authority = f"Urban Local Body / Planning Authority under Maharashtra UDCPR ({city or 'Maharashtra'})"
    elif state and "karnataka" in state.lower():
        authority = f"Local Planning Authority / Municipal Corporation ({city or 'Karnataka'})"
    elif city:
        authority = f"Municipal Planning Authority — {city}"

    constraints: List[str] = []
    if nearby_osm.get("water_bodies_count", 0) > 0:
        constraints.append(
            f"OSM detected {nearby_osm['water_bodies_count']} water body/waterway feature(s) within 250m; verify riparian/flood-line buffer with irrigation/revenue authority."
        )
    if nearby_osm.get("roads_count", 0) > 0:
        constraints.append(
            f"OSM detected {nearby_osm['roads_count']} nearby road segment(s); verify official road width and front setback requirement."
        )
    else:
        constraints.append("Road access width could not be verified from open GIS data; attach municipal road-width certificate.")

    missing_docs = [
        "7/12 Extract / Property Card / Title Deed",
        "Official Zoning & Land-Use Certificate from Local Planning Authority",
        "Demarcated Survey Plan / Measurement Sheet",
        "NOC from Fire Department / Airport Authority / Coastal or Environmental Authority (if applicable)",
        "RERA Registration Declaration & Sanctioned Plan Undertaking",
    ]

    return {
        "identified_authority": authority,
        "applicable_jurisdiction": jurisdiction,
        "administrative_context": {"city": city, "state": state, "country": country},
        "verification_status": "UNVERIFIED_PRELIMINARY",
        "disclaimer": (
            "Preliminary automated screening only. This system cannot grant construction permission or "
            "conclusively verify land ownership, statutory zoning, title, or municipal approval."
        ),
        "potential_constraints": constraints,
        "missing_documents_checklist": missing_docs,
        "source_links": [
            {"label": "OpenStreetMap location (community data, not authoritative)", "url": f"https://www.openstreetmap.org/#map=17/{lat}/{lon}"},
            *_rera_link(state_code),
        ],
        "data_sources": GIS_DATA_SOURCES,
        "official_gis_available": False,
        "warning": NO_OFFICIAL_GIS_WARNING,
    }
