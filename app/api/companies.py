"""Careers-page / company endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel, HttpUrl

from ..db import mongo
from ..services import pipeline

router = APIRouter(prefix="/api/companies", tags=["companies"])


def _serialise(c: dict) -> dict:
    c.pop("_id", None)
    for k in ("created_at", "last_scraped"):
        v = c.get(k)
        if v is not None and hasattr(v, "isoformat"):
            c[k] = v.isoformat()
    return c


@router.get("")
def list_companies(
    industry: Optional[str] = None,
    discovered: Optional[bool] = None,
    limit: int = Query(500, ge=1, le=5000),
):
    q: dict = {}
    if industry:
        q["industry"] = industry
    if discovered is not None:
        q["discovered"] = discovered
    cur = mongo.companies().find(q).sort("name", 1).limit(limit)
    items = [_serialise(c) for c in cur]
    # Attach live job counts
    counts = {x["_id"]: x["n"] for x in mongo.jobs().aggregate([{"$group": {"_id": "$company_slug", "n": {"$sum": 1}}}])}
    for c in items:
        c["jobs"] = counts.get(c["slug"], 0)
    return {"count": len(items), "companies": items}


class CompanyIn(BaseModel):
    name: str
    url: HttpUrl
    industry: Optional[str] = None


@router.post("")
def create_company(body: CompanyIn):
    doc = pipeline.add_company(name=body.name, url=str(body.url), industry=body.industry)
    return _serialise(doc)


@router.post("/discover")
def discover(url: str = Query(..., description="A page (often a careers index) to scan for ATS links")):
    added = pipeline.discover_from_url(url)
    return {"discovered": len(added), "items": added}
