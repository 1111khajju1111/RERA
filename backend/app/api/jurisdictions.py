"""India jurisdiction registry and transparent regulatory coverage endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.jurisdictions.coverage import PLAIN_MESSAGES, compute_coverage
from app.jurisdictions.india import (
    ALL_JURISDICTIONS,
    COUNTRY_CODE,
    COUNTRY_NAME,
    REGULATION_CATEGORIES,
    REGULATION_LEVELS,
    get_jurisdiction,
    serialize,
)
from app.compliance.ap_rules import OCCUPANCY_TYPES
from app.models.auth import User
from app.models.compliance import ComplianceRule, Regulation

jurisdictions_router = APIRouter(prefix="/api/jurisdictions", tags=["Jurisdictions"])


@jurisdictions_router.get("")
def list_jurisdictions(
    q: Optional[str] = Query(default=None, max_length=80),
    kind: Optional[str] = Query(default=None, pattern="^(STATE|UT)$"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """All 28 States and 8 Union Territories with live coverage status. Public (no login needed)."""
    coverage = compute_coverage(db)
    items: List[Dict[str, Any]] = []
    needle = (q or "").strip().lower()
    for j in ALL_JURISDICTIONS:
        if kind and j.kind != kind:
            continue
        if needle and needle not in j.name.lower() and needle != j.code.lower() and not any(
            needle in c.name.lower() for c in j.cities
        ):
            continue
        cov = coverage[j.code]
        items.append({**serialize(j), "coverage": cov})
    counts: Dict[str, int] = {}
    for cov in coverage.values():
        counts[cov["status"]] = counts.get(cov["status"], 0) + 1
    return {
        "country": {"code": COUNTRY_CODE, "name": COUNTRY_NAME},
        "total_states": sum(1 for j in ALL_JURISDICTIONS if j.kind == "STATE"),
        "total_union_territories": sum(1 for j in ALL_JURISDICTIONS if j.kind == "UT"),
        "coverage_summary": counts,
        "status_definitions": PLAIN_MESSAGES,
        "regulation_levels": REGULATION_LEVELS,
        "regulation_categories": REGULATION_CATEGORIES,
        "occupancy_types": OCCUPANCY_TYPES,
        "notice": (
            "Every State and Union Territory can be selected for drawing analysis. Selection does not mean "
            "building rules for that place are in the system: check the coverage status."
        ),
        "items": items,
    }


@jurisdictions_router.get("/{code}")
def get_jurisdiction_detail(
    code: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    j = get_jurisdiction(code)
    if j is None:
        raise HTTPException(status_code=404, detail="Unknown Indian State or Union Territory code.")
    keys = [j.iso_code, *j.rule_set_keys]
    rules = db.scalars(
        select(ComplianceRule).where(
            ComplianceRule.is_active.is_(True),
            (ComplianceRule.jurisdiction.in_(keys)) | (ComplianceRule.state_code == j.code),
        ).order_by(ComplianceRule.rule_code)
    ).all()
    regs = db.scalars(
        select(Regulation).where((Regulation.jurisdiction.in_(keys)) | (Regulation.state_code == j.code))
    ).all()
    return {
        **serialize(j),
        "coverage": compute_coverage(db)[j.code],
        "rules": [
            {
                "rule_code": r.rule_code, "name": r.name, "category": r.category,
                "regulation_level": r.regulation_level, "verification_status": r.verification_status,
                "source_document": r.source_document, "clause_ref": r.clause_ref, "version": r.version,
            }
            for r in rules
        ],
        "documents": [
            {
                "id": str(g.id), "title": g.title, "authority": g.authority,
                "verification_status": g.verification_status, "regulation_level": g.regulation_level,
                "source_url": g.source_url, "effective_date": g.effective_date,
            }
            for g in regs
        ],
    }
