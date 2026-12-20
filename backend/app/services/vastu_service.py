"""Independent Traditional Vastu Shastra Advisory Module (excluded from statutory compliance)."""

from __future__ import annotations

import math
from typing import Any, Dict, List

VASTU_GUIDELINES: Dict[str, Dict[str, Any]] = {
    "entrance": {
        "preferred": ["N", "NE", "E"],
        "advice": "Traditional Vastu recommends North, North-East, or East main entrances for morning daylight.",
    },
    "kitchen": {
        "preferred": ["SE", "NW"],
        "advice": "Traditional Vastu prefers South-East (Agni corner) or North-West as secondary option for kitchens.",
    },
    "bedroom": {
        "preferred": ["SW", "S", "W"],
        "advice": "Master bedrooms are traditionally placed in the South-West; guest/children bedrooms in West or North-West.",
    },
    "living": {
        "preferred": ["N", "E", "NE"],
        "advice": "Living rooms are traditionally oriented toward North, East, or North-East.",
    },
    "bathroom": {
        "preferred": ["NW", "W"],
        "advice": "Traditional Vastu advises placing toilets/bathrooms in the North-West or West sector, avoiding North-East.",
    },
    "prayer": {
        "preferred": ["NE", "N", "E"],
        "advice": "Prayer / pooja spaces are traditionally recommended in the North-East sector.",
    },
}


def _bearing_to_sector(angle_deg: float) -> str:
    sectors = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    idx = int(((angle_deg + 22.5) % 360.0) / 45.0)
    return sectors[idx]


def analyze_vastu_advisory(
    *,
    rooms: List[Dict[str, Any]],
    north_angle_deg: float = 0.0,
) -> Dict[str, Any]:
    """Compute traditional directional orientation advisory for recognized rooms."""
    valid_rooms = [r for r in rooms if r.get("centroid_x") is not None and r.get("centroid_y") is not None]
    if not valid_rooms:
        return {
            "observations": [],
            "message": "No room coordinates available for orientation analysis.",
            "advisory_disclaimer": (
                "Traditional Vastu advisory only. Never included in statutory RERA or building-code compliance scores."
            ),
        }

    cx = sum(float(r["centroid_x"]) for r in valid_rooms) / len(valid_rooms)
    cy = sum(float(r["centroid_y"]) for r in valid_rooms) / len(valid_rooms)

    observations: List[Dict[str, Any]] = []
    for r in valid_rooms:
        dx = float(r["centroid_x"]) - cx
        dy = float(r["centroid_y"]) - cy
        if abs(dx) < 0.25 and abs(dy) < 0.25:
            sector = "CENTER"
        else:
            # Azimuth clockwise from +Y (default North), adjusted by north_angle_deg
            azimuth = (math.degrees(math.atan2(dx, dy)) - north_angle_deg) % 360.0
            sector = _bearing_to_sector(azimuth)

        rtype = r.get("room_type", "unclassified")
        guide = VASTU_GUIDELINES.get(rtype)
        if guide:
            aligned = sector in guide["preferred"]
            interpretation = (
                f"Traditionally aligned ({sector} is among preferred sectors: {', '.join(guide['preferred'])})."
                if aligned
                else f"Traditional variance: placed in {sector}; Vastu typically prefers {', '.join(guide['preferred'])}."
            )
            suggestion = None if aligned else guide["advice"]
        else:
            aligned = None
            interpretation = f"Located in {sector} sector relative to plan centroid."
            suggestion = "Verify room function label if specific traditional advisory is desired."

        observations.append({
            "room_name": r.get("name"),
            "room_type": rtype,
            "detected_sector": sector,
            "traditionally_aligned": aligned,
            "interpretation": interpretation,
            "optional_suggestion": suggestion,
            "confidence": r.get("confidence", 0.6),
        })

    return {
        "north_angle_deg": north_angle_deg,
        "observations": observations,
        "advisory_disclaimer": (
            "Traditional Vastu advisory only. Excluded from statutory RERA and building-code compliance scores."
        ),
    }
