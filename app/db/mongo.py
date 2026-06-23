"""MongoDB client, collections, and indexes (including TTL for auto-cleanup)."""
from __future__ import annotations

from pymongo import MongoClient, ASCENDING, DESCENDING, TEXT
from pymongo.collection import Collection
from pymongo.database import Database

from ..config import get_settings

_client: MongoClient | None = None
_db: Database | None = None


def get_client() -> MongoClient:
    global _client
    if _client is None:
        settings = get_settings()
        _client = MongoClient(settings.mongodb_uri, tz_aware=True)
    return _client


def get_db() -> Database:
    global _db
    if _db is None:
        settings = get_settings()
        _db = get_client()[settings.mongodb_db]
        _ensure_indexes(_db)
    return _db


def jobs() -> Collection:
    return get_db()["jobs"]


def companies() -> Collection:
    return get_db()["companies"]


def runs() -> Collection:
    return get_db()["runs"]


def _ensure_indexes(db: Database) -> None:
    settings = get_settings()
    ttl_seconds = max(1, settings.job_ttl_days) * 24 * 60 * 60

    # Jobs — dedupe by apply_url; TTL on last_seen for auto-removal after N days
    jobs_col = db["jobs"]
    jobs_col.create_index("apply_url", unique=True, name="uniq_apply_url")
    jobs_col.create_index([("company_slug", ASCENDING)], name="by_company")
    jobs_col.create_index([("keywords", ASCENDING)], name="by_keywords")
    jobs_col.create_index([("last_seen", DESCENDING)], name="by_last_seen")
    jobs_col.create_index(
        "last_seen",
        expireAfterSeconds=ttl_seconds,
        name="ttl_last_seen",
    )
    jobs_col.create_index(
        [("title", TEXT), ("description", TEXT), ("company", TEXT), ("keywords", TEXT)],
        name="text_search",
        default_language="english",
    )

    # Companies / careers pages — dedupe by URL
    comps = db["companies"]
    comps.create_index("slug", unique=True, name="uniq_slug")
    comps.create_index("url", unique=True, sparse=True, name="uniq_url")
    comps.create_index("ats", name="by_ats")
    comps.create_index("discovered", name="by_discovered")


def reset_ttl_index() -> None:
    """Drop & recreate the TTL index (call if JOB_TTL_DAYS changes)."""
    col = jobs()
    try:
        col.drop_index("ttl_last_seen")
    except Exception:
        pass
    ttl_seconds = max(1, get_settings().job_ttl_days) * 24 * 60 * 60
    col.create_index("last_seen", expireAfterSeconds=ttl_seconds, name="ttl_last_seen")
