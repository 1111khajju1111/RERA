"""Unit normalisation and conversion shared by the compliance engine and evaluation module."""

from __future__ import annotations

from typing import Dict, Optional, Tuple

# canonical unit -> (dimension, factor to SI base of that dimension)
_UNITS: Dict[str, Tuple[str, float]] = {
    "m": ("length", 1.0),
    "mm": ("length", 0.001),
    "cm": ("length", 0.01),
    "km": ("length", 1000.0),
    "ft": ("length", 0.3048),
    "in": ("length", 0.0254),
    "sqm": ("area", 1.0),
    "sqft": ("area", 0.09290304),
    "sqmm": ("area", 1e-6),
    "sqcm": ("area", 1e-4),
    "ha": ("area", 10000.0),
    "%": ("percent", 1.0),
    "ratio": ("ratio", 1.0),
    "spaces": ("count", 1.0),
    "count": ("count", 1.0),
    "floors": ("count", 1.0),
    "bool": ("boolean", 1.0),
}

_ALIASES: Dict[str, str] = {
    "meter": "m", "meters": "m", "metre": "m", "metres": "m",
    "millimeter": "mm", "millimeters": "mm", "millimetre": "mm", "millimetres": "mm",
    "centimeter": "cm", "centimeters": "cm",
    "feet": "ft", "foot": "ft", "'": "ft",
    "inch": "in", "inches": "in",
    "m2": "sqm", "m²": "sqm", "sq.m": "sqm", "sq m": "sqm", "sq.m.": "sqm", "square meter": "sqm",
    "ft2": "sqft", "ft²": "sqft", "sq.ft": "sqft", "sq ft": "sqft", "square feet": "sqft",
    "mm2": "sqmm", "cm2": "sqcm", "hectare": "ha",
    "percent": "%", "pct": "%",
    "far": "ratio", "fsi": "ratio",
    "space": "spaces", "nos": "count", "no.": "count", "number": "count",
    "boolean": "bool", "yes/no": "bool",
}


def normalize_unit(unit: Optional[str]) -> Optional[str]:
    if unit is None:
        return None
    u = str(unit).strip().lower()
    if u == "":
        return None
    u = _ALIASES.get(u, u)
    return u if u in _UNITS else None


def convert(value: float, from_unit: Optional[str], to_unit: Optional[str]) -> Optional[float]:
    """Convert ``value`` between compatible units.

    Returns ``None`` when units are unknown or of different dimensions, so callers
    can raise a NEEDS REVIEW state instead of comparing incompatible numbers.
    A missing ``from_unit`` is assumed to already be in ``to_unit``.
    """
    if from_unit is None or str(from_unit).strip() == "" or to_unit is None or str(to_unit).strip() == "":
        return float(value)
    from_n = normalize_unit(from_unit)
    to_n = normalize_unit(to_unit)
    if from_n is None or to_n is None:
        same = str(from_unit).strip().lower() == str(to_unit).strip().lower()
        return float(value) if same else None
    d_from, f_from = _UNITS[from_n]
    d_to, f_to = _UNITS[to_n]
    if d_from != d_to:
        return None
    return float(value) * f_from / f_to


def dimension(unit: Optional[str]) -> Optional[str]:
    n = normalize_unit(unit)
    return _UNITS[n][0] if n else None
