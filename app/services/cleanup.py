"""Daily housekeeping. The TTL index on `jobs.last_seen` actually does the
deletion automatically (Mongo background thread, ~60s granularity).
This module exposes a manual sweep + a daily scheduler entry point so the
behaviour is auditable and forceable from the API.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..config import get_settings
from ..db import mongo


def cleanup_old_jobs(*, days: int | None = None) -> dict:
    days = days or get_settings().job_ttl_days
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    res = mongo.jobs().delete_many({"last_seen": {"$lt": cutoff}})
    return {"deleted": res.deleted_count, "cutoff": cutoff.isoformat(), "days": days}
