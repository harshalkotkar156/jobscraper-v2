"""Maintenance: manual cleanup trigger."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query

from ..services import cleanup

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/cleanup")
def manual_cleanup(days: Optional[int] = Query(None, ge=1, le=3650)):
    """Force-delete jobs older than N days (defaults to JOB_TTL_DAYS).
    Note: Mongo's TTL index runs this automatically once a minute."""
    return cleanup.cleanup_old_jobs(days=days)
