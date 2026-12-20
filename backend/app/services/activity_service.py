"""Activity logging helper for UTC-timestamped auditability."""

from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.analysis import ActivityLog


def log_activity(
    db: Session,
    *,
    action_type: str,
    description: str,
    user_id: Optional[uuid.UUID] = None,
    project_id: Optional[uuid.UUID] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> ActivityLog:
    """Persist a UTC-timestamped activity event into the database."""
    entry = ActivityLog(
        project_id=project_id,
        user_id=user_id,
        action_type=action_type,
        description=description,
        entity_type=entity_type,
        entity_id=entity_id,
        metadata_json=metadata or {},
    )
    db.add(entry)
    return entry
