"""Job search/filter endpoints."""
from __future__ import annotations

import re
from typing import Optional

from fastapi import APIRouter, Query

from ..db import mongo

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _serialise(doc: dict) -> dict:
    doc.pop("_id", None)
    for k in ("first_seen", "last_seen"):
        v = doc.get(k)
        if v is not None and hasattr(v, "isoformat"):
            doc[k] = v.isoformat()
    return doc


@router.get("")
def list_jobs(
    q: Optional[str] = Query(None, description="Free text — matches title/desc/company"),
    keywords: Optional[str] = Query(None, description="Comma-separated. AND match: 'python,aws'"),
    any_keyword: Optional[str] = Query(None, description="Comma-separated. OR match"),
    company: Optional[str] = None,
    ats: Optional[str] = None,
    location: Optional[str] = None,
    limit: int = Query(100, ge=1, le=1000),
    skip: int = Query(0, ge=0),
):
    query: dict = {}
    if keywords:
        kws = [k.strip().lower() for k in keywords.split(",") if k.strip()]
        if kws:
            query["keywords"] = {"$all": kws}
    if any_keyword:
        kws = [k.strip().lower() for k in any_keyword.split(",") if k.strip()]
        if kws:
            query.setdefault("keywords", {})
            query["keywords"]["$in"] = kws
    if company:
        query["company_slug"] = re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-")
    if ats:
        query["source_ats"] = ats
    if location:
        query["location"] = {"$regex": re.escape(location), "$options": "i"}
    if q:
        # Use Mongo text index when no other free-text clash
        query["$text"] = {"$search": q}

    cur = mongo.jobs().find(query, {"description": 0}).sort("last_seen", -1).skip(skip).limit(limit)
    items = [_serialise(d) for d in cur]
    total = mongo.jobs().count_documents(query)
    return {"total": total, "count": len(items), "skip": skip, "limit": limit, "jobs": items}


@router.get("/search")
def search_by_keywords(
    keywords: str = Query(..., description="Comma-separated keywords; AND match by default"),
    mode: str = Query("all", pattern="^(all|any)$"),
    limit: int = Query(100, ge=1, le=1000),
    skip: int = Query(0, ge=0),
):
    """Primary keyword-filter endpoint requested for downstream apps."""
    kws = [k.strip().lower() for k in keywords.split(",") if k.strip()]
    if not kws:
        return {"total": 0, "count": 0, "jobs": []}
    op = "$all" if mode == "all" else "$in"
    query = {"keywords": {op: kws}}
    cur = mongo.jobs().find(query).sort("last_seen", -1).skip(skip).limit(limit)
    items = [_serialise(d) for d in cur]
    total = mongo.jobs().count_documents(query)
    return {"total": total, "count": len(items), "keywords": kws, "mode": mode, "jobs": items}


@router.get("/{apply_url_or_id:path}")
def get_job(apply_url_or_id: str):
    """Lookup by apply_url (URL-encoded) — useful for inspecting full description."""
    doc = mongo.jobs().find_one({"apply_url": apply_url_or_id})
    if not doc:
        return {"error": "not found"}
    return _serialise(doc)
