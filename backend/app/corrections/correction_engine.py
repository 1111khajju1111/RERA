"""Non-destructive Automated Fault Correction proposals & revision history."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.compliance.engine import collect_project_parameters
from app.models.analysis import CorrectionProposal, CorrectionRevision
from app.models.compliance import ComplianceFinding, ComplianceRule
from app.models.project import Project
from app.services.activity_service import log_activity


def generate_correction_proposals_for_project(
    db: Session,
    *,
    project: Project,
    user_id: uuid.UUID,
) -> List[CorrectionProposal]:
    """Compute non-destructive correction proposals for failed findings with sufficient data."""
    latest_findings = db.scalars(
        select(ComplianceFinding)
        .where(ComplianceFinding.project_id == project.id, ComplianceFinding.status == "FAIL")
        .order_by(desc(ComplianceFinding.created_at))
    ).all()

    # Deduplicate by rule_code (keep latest)
    seen_codes = set()
    failed_findings = []
    for f in latest_findings:
        if f.rule_code not in seen_codes:
            seen_codes.add(f.rule_code)
            failed_findings.append(f)

    params, _ = collect_project_parameters(db, project)
    created_proposals: List[CorrectionProposal] = []

    for finding in failed_findings:
        existing = db.scalar(
            select(CorrectionProposal).where(
                CorrectionProposal.finding_id == finding.id,
                CorrectionProposal.status == "PROPOSED",
            )
        )
        if existing is not None:
            created_proposals.append(existing)
            continue

        rule = db.get(ComplianceRule, finding.rule_id) if finding.rule_id else None
        if finding.measured_value is None or finding.required_value is None:
            continue

        measured = finding.measured_value
        required = finding.required_value
        op = rule.operator if rule else "<="

        orig_params: Dict[str, Any] = {
            "parameter_key": rule.parameter_key if rule else finding.category,
            "value": measured,
            "unit": finding.unit,
        }
        proposed_params: Dict[str, Any] = dict(orig_params)
        delta_geom: Dict[str, Any] = {"non_destructive_layer": "PROPOSED_REVISION_1", "requires_structural_signoff": True}

        if op == ">=":
            deficit = round(required - measured, 3)
            proposed_val = round(required, 3)
            proposed_params["value"] = proposed_val
            title = f"Increase {finding.rule_name} by {deficit} {finding.unit or ''}".strip()
            rationale = (
                f"Measured {measured} {finding.unit} is below the required minimum {required} {finding.unit} "
                f"under {rule.clause_ref if rule else 'applicable code'}. Proposal adjusts the non-destructive "
                f"design envelope by +{deficit} {finding.unit}."
            )
            delta_geom["adjustment_type"] = "expand_or_shift"
            delta_geom["delta_value"] = deficit
        elif op == "<=":
            excess = round(measured - required, 3)
            proposed_val = round(required, 3)
            proposed_params["value"] = proposed_val
            title = f"Reduce {finding.rule_name} by {excess} {finding.unit or ''}".strip()
            rationale = (
                f"Measured {measured} {finding.unit} exceeds the maximum allowed {required} {finding.unit} "
                f"under {rule.clause_ref if rule else 'applicable code'}. Proposal trims envelope by -{excess} {finding.unit}."
            )
            delta_geom["adjustment_type"] = "reduce_envelope"
            delta_geom["delta_value"] = -excess
        else:
            continue

        recheck = {
            "simulated_status": "PASS",
            "original_value": measured,
            "proposed_value": proposed_val,
            "required_value": required,
            "unit": finding.unit,
            "note": "Proposal requires licensed architect/structural engineer approval before CAD revision.",
        }

        proposal = CorrectionProposal(
            project_id=project.id,
            finding_id=finding.id,
            title=title,
            rationale=rationale,
            original_parameters=orig_params,
            proposed_parameters=proposed_params,
            proposed_geometry_delta=delta_geom,
            status="PROPOSED",
            requires_professional_approval=True,
            recheck_result_json=recheck,
        )
        db.add(proposal)
        db.flush()

        rev_count = len(
            db.scalars(select(CorrectionRevision).where(CorrectionRevision.project_id == project.id)).all()
        )
        db.add(
            CorrectionRevision(
                project_id=project.id,
                proposal_id=proposal.id,
                revision_number=rev_count + 1,
                action="PROPOSE",
                state_snapshot={"original": orig_params, "proposed": proposed_params},
                actor_id=user_id,
            )
        )
        created_proposals.append(proposal)

    if created_proposals:
        log_activity(
            db,
            user_id=user_id,
            project_id=project.id,
            action_type="CORRECTIONS_GENERATED",
            description=f"Generated {len(created_proposals)} non-destructive correction proposal(s)",
            entity_type="correction_proposal",
            entity_id=str(project.id),
        )
    db.commit()
    return created_proposals
