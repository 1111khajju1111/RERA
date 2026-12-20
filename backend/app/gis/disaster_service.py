"""Historical disaster and environmental exposure lookup using USGS & NASA EONET public APIs."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

import httpx


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def fetch_historical_disasters(lat: float, lon: float, radius_km: int = 250) -> Dict[str, Any]:
    """Fetch documented historical earthquakes (USGS) and natural hazard events (NASA EONET)."""
    events: List[Dict[str, Any]] = []
    source_statuses: List[Dict[str, Any]] = []

    # 1. USGS Earthquake Catalog (last 10 years within radius_km, min magnitude 3.5)
    start_time = (datetime.now(timezone.utc) - timedelta(days=3650)).strftime("%Y-%m-%d")
    try:
        resp = httpx.get(
            "https://earthquake.usgs.gov/fdsnws/event/1/query",
            params={
                "format": "geojson",
                "latitude": lat,
                "longitude": lon,
                "maxradiuskm": radius_km,
                "starttime": start_time,
                "minmagnitude": 3.5,
                "limit": 20,
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        features = resp.json().get("features", [])
        source_statuses.append({"source": "USGS Earthquake Hazards Program", "status": "AVAILABLE", "records": len(features)})
        for feat in features:
            props = feat.get("properties", {})
            coords = feat.get("geometry", {}).get("coordinates", [lon, lat])
            ev_lon, ev_lat = float(coords[0]), float(coords[1])
            ts_ms = props.get("time")
            ev_date = (
                datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d")
                if ts_ms
                else None
            )
            events.append({
                "category": "earthquake",
                "title": props.get("title") or "Seismic Event",
                "event_date": ev_date,
                "area_description": props.get("place") or "Regional seismic zone",
                "latitude": ev_lat,
                "longitude": ev_lon,
                "distance_km": _haversine_km(lat, lon, ev_lat, ev_lon),
                "magnitude_or_severity": f"M {props.get('mag')}" if props.get("mag") is not None else None,
                "data_source": "USGS Earthquake Catalog API",
                "data_coverage": f"10-year window within {radius_km} km (M >= 3.5)",
                "uncertainty_note": "Historical seismic catalog record; does not predict future earthquake probability.",
            })
    except Exception as exc:
        source_statuses.append({"source": "USGS Earthquake Hazards Program", "status": "UNAVAILABLE", "error": str(exc)})

    # 2. NASA EONET (floods, severe storms/cyclones, landslides, wildfires)
    try:
        resp = httpx.get(
            "https://eonet.gsfc.nasa.gov/api/v3/events",
            params={"status": "all", "limit": 50},
            timeout=10.0,
        )
        resp.raise_for_status()
        eonet_events = resp.json().get("events", [])
        matched_eonet = 0
        for ev in eonet_events:
            cats = [c.get("id", "").lower() for c in ev.get("categories", [])]
            cat_label = "other"
            if any("flood" in c for c in cats):
                cat_label = "flood"
            elif any("storm" in c or "cyclone" in c for c in cats):
                cat_label = "cyclone"
            elif any("landslide" in c for c in cats):
                cat_label = "landslide"
            elif any("fire" in c for c in cats):
                cat_label = "fire"
            else:
                continue

            geoms = ev.get("geometry", [])
            if not geoms:
                continue
            coords = geoms[-1].get("coordinates", [])
            if not isinstance(coords, list) or len(coords) < 2 or not isinstance(coords[0], (int, float)):
                continue
            ev_lon, ev_lat = float(coords[0]), float(coords[1])
            dist = _haversine_km(lat, lon, ev_lat, ev_lon)
            if dist <= max(radius_km, 500):
                matched_eonet += 1
                events.append({
                    "category": cat_label,
                    "title": ev.get("title", "Natural Hazard Event"),
                    "event_date": str(geoms[-1].get("date", ""))[:10] or None,
                    "area_description": f"Within {dist} km of site",
                    "latitude": ev_lat,
                    "longitude": ev_lon,
                    "distance_km": dist,
                    "magnitude_or_severity": ev.get("categories", [{}])[0].get("title"),
                    "data_source": "NASA EONET v3",
                    "data_coverage": "Global NASA Earth Observatory Natural Event Tracker (within 500 km)",
                    "uncertainty_note": "Historical exposure indicator only; does not establish predictive risk probability.",
                })
        source_statuses.append({"source": "NASA EONET v3", "status": "AVAILABLE", "records": matched_eonet})
    except Exception as exc:
        source_statuses.append({"source": "NASA EONET v3", "status": "UNAVAILABLE", "error": str(exc)})

    events.sort(key=lambda e: e.get("distance_km") or 9999.0)

    return {
        "indicator_type": "HISTORICAL_EXPOSURE_INDICATOR",
        "disclaimer": (
            "Historical incident records are displayed strictly as past exposure indicators. "
            "They do not constitute a scientifically validated future disaster prediction or probability score."
        ),
        "source_statuses": source_statuses,
        "events": events,
    }
