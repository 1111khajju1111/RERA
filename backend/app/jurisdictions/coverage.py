"""Transparent regulatory coverage status, computed from the rule and regulation tables.

Statuses
--------
VERIFIED            Authoritative sources reviewed and every active rule is VERIFIED.
PARTIALLY VERIFIED  Some sources or rules are verified, others are not yet.
NEEDS REVIEW        Rules or documents exist but none has been verified, or they conflict.
NOT AVAILABLE       No reliable rules or sources have been added for this place yet.

The status is never inferred from the selector list. A State appearing in the
dropdown says nothing about whether its rules are in the system.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.jurisdictions.india import (
    ALL_JURISDICTIONS,
    CENTRAL_RULE_SET_KEYS,
    REGULATORY_HIERARCHY,
    Jurisdiction,
    get_jurisdiction,
)
from app.jurisdictions.sources import CENTRAL_SOURCES, sources_for
from app.models.compliance import ComplianceRule, Regulation

VERIFIED = "VERIFIED"
PARTIAL = "PARTIALLY VERIFIED"
NEEDS_REVIEW = "NEEDS REVIEW"
NOT_AVAILABLE = "NOT AVAILABLE"

NO_VERIFIED_RULES = "Rules not yet verified for this jurisdiction. Manual regulatory review is required."

# Verification vocabulary of the brief (Part 2.3). Stored rows keep "NEEDS REVIEW" for compatibility;
# it is shown as NEEDS HUMAN REVIEW. NOT VERIFIED = an official source is known but nothing is encoded.
STATUS_LABELS = {VERIFIED: "VERIFIED", PARTIAL: "PARTIALLY VERIFIED", NEEDS_REVIEW: "NEEDS HUMAN REVIEW",
                 NOT_AVAILABLE: "NOT AVAILABLE", "NOT VERIFIED": "NOT VERIFIED"}

PLAIN_MESSAGES = {
    VERIFIED: "Rules for this place have been checked against official sources.",
    PARTIAL: "Some rules for this place have been checked against official sources. Others still need checking.",
    NEEDS_REVIEW: (
        f"{NO_VERIFIED_RULES} Some rules are loaded, but nobody has confirmed them against the official documents yet, "
        "so treat any result as a guide only."
    ),
    NOT_AVAILABLE: (
        f"{NO_VERIFIED_RULES} We can still read and measure your drawing, but no local building rule will be marked "
        "as passed or failed."
    ),
}


def _state_keys(j: Jurisdiction) -> List[str]:
    return [j.iso_code, *j.rule_set_keys]


def _status_from(rule_statuses: List[str], reg_statuses: List[str]) -> str:
    if not rule_statuses and not reg_statuses:
        return NOT_AVAILABLE
    if rule_statuses:
        verified = sum(1 for s in rule_statuses if s == VERIFIED)
        if verified == len(rule_statuses):
            return VERIFIED if all(s == VERIFIED for s in reg_statuses or [VERIFIED]) else PARTIAL
        if verified > 0:
            return PARTIAL
        return NEEDS_REVIEW
    # documents only, no machine-checkable rules yet
    return PARTIAL if any(s == VERIFIED for s in reg_statuses) else NEEDS_REVIEW


def compute_coverage(db: Session) -> Dict[str, Dict[str, Any]]:
    rules = db.scalars(select(ComplianceRule).where(ComplianceRule.is_active.is_(True))).all()
    regs = db.scalars(select(Regulation)).all()

    rules_by_key: Dict[str, List[ComplianceRule]] = defaultdict(list)
    for r in rules:
        rules_by_key[r.jurisdiction].append(r)
        if r.state_code:
            j = get_jurisdiction(r.state_code)
            if j and r.jurisdiction not in _state_keys(j):
                rules_by_key[j.iso_code].append(r)
    regs_by_key: Dict[str, List[Regulation]] = defaultdict(list)
    for g in regs:
        regs_by_key[g.jurisdiction].append(g)
        if g.state_code:
            j = get_jurisdiction(g.state_code)
            if j and g.jurisdiction not in _state_keys(j):
                regs_by_key[j.iso_code].append(g)

    central_rules = [r for k in CENTRAL_RULE_SET_KEYS for r in rules_by_key.get(k, [])]
    central_regs = [g for k in CENTRAL_RULE_SET_KEYS for g in regs_by_key.get(k, [])]

    out: Dict[str, Dict[str, Any]] = {}
    for j in ALL_JURISDICTIONS:
        s_rules = [r for k in _state_keys(j) for r in rules_by_key.get(k, [])]
        s_regs = [g for k in _state_keys(j) for g in regs_by_key.get(k, [])]
        status = _status_from([r.verification_status for r in s_rules], [g.verification_status for g in s_regs])
        categories = sorted({r.category for r in s_rules})
        out[j.code] = {
            "status_label": STATUS_LABELS[status],
            "matrix": _matrix(j, s_rules, s_regs, central_rules, central_regs),
            "code": j.code,
            "name": j.name,
            "kind": j.kind,
            "status": status,
            "plain_message": PLAIN_MESSAGES[status],
            "state_rule_count": len(s_rules),
            "state_verified_rule_count": sum(1 for r in s_rules if r.verification_status == VERIFIED),
            "state_document_count": len(s_regs),
            "rule_categories": categories,
            "central_rule_count": len(central_rules),
            "central_document_count": len(central_regs),
            "rule_set_keys": [j.iso_code, *j.rule_set_keys],
            "physical_rules_available": any(not r.is_statutory_rera for r in s_rules),
        }
    return out


def coverage_for_state(db: Session, state_code: str | None) -> Dict[str, Any]:
    j = get_jurisdiction(state_code)
    if j is None:
        return {
            "code": None,
            "status": NOT_AVAILABLE,
            "plain_message": "No State or Union Territory has been selected for this project yet.",
            "state_rule_count": 0,
            "physical_rules_available": False,
        }
    return compute_coverage(db)[j.code]


def _layer_items(items, layer) -> list:
    cats = set(layer["categories"])
    lvls = set(layer["levels"])
    return [x for x in items if (getattr(x, "regulation_category", None) in cats)
            or (getattr(x, "regulation_level", None) in lvls and getattr(x, "regulation_category", None) is None)]


def _matrix(j: Jurisdiction, s_rules, s_regs, central_rules, central_regs) -> Dict[str, Any]:
    """Per-layer coverage for one State/UT, computed from the database plus the official source register."""
    src = sources_for(j.code)
    layers: List[Dict[str, Any]] = []
    for layer in REGULATORY_HIERARCHY:
        rules = _layer_items(central_rules if layer["key"] == "central" else s_rules, layer)
        regs = _layer_items(central_regs if layer["key"] == "central" else s_regs, layer)
        status = _status_from([r.verification_status for r in rules], [g.verification_status for g in regs])
        source = None
        if layer["key"] == "state_building" and src.get("building_rules"):
            source = src["building_rules"]
            if status == NOT_AVAILABLE:
                status = "NOT VERIFIED"
        if layer["key"] == "central":
            source = CENTRAL_SOURCES[0]
        layers.append({"key": layer["key"], "label": layer["label"], "status": status, "status_label": STATUS_LABELS[status],
                       "rule_count": len(rules), "verified_rule_count": sum(1 for r in rules if r.verification_status == VERIFIED),
                       "document_count": len(regs), "source": source})
    rera = src.get("rera_portal")
    return {
        "rera_official_source": {"status": "OFFICIAL SOURCE LISTED" if rera else NOT_AVAILABLE, "source": rera},
        "layers": layers,
        "verified_rule_count": sum(1 for r in s_rules if r.verification_status == VERIFIED),
    }
