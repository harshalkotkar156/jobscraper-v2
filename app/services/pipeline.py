"""Scrape orchestration: load companies → detect ATS → scrape → upsert to Mongo."""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from pymongo import ReturnDocument

from ..config import get_settings
from ..db import mongo
from ..scrapers import REGISTRY
from ..scrapers.base import ScrapeError, client
from .detect import detect, discover_links
from .keywords import extract_keywords

SEED_FILE = Path(__file__).resolve().parent.parent / "seed" / "companies.json"


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-") or hashlib.sha1((name or "").encode()).hexdigest()[:8]


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --------------- Company registry ---------------

def seed_companies_if_empty() -> int:
    """Load companies.json into Mongo on first run. Returns number inserted."""
    col = mongo.companies()
    if col.estimated_document_count() > 0:
        return 0
    if not SEED_FILE.exists():
        return 0
    raw = json.loads(SEED_FILE.read_text())
    inserted = 0
    for r in raw:
        if not r.get("url"):
            continue
        slug = slugify(r["name"])
        try:
            col.insert_one({
                "slug": slug,
                "name": r["name"],
                "industry": r.get("industry"),
                "url": r["url"],
                "ats": None,
                "ats_slug": None,
                "discovered": False,
                "last_scraped": None,
                "last_status": None,
                "created_at": _now(),
            })
            inserted += 1
        except Exception:
            pass
    return inserted


def list_companies(*, industry: str | None = None, limit: int | None = None) -> list[dict]:
    q: dict = {}
    if industry:
        q["industry"] = {"$regex": f"^{re.escape(industry)}$", "$options": "i"}
    cur = mongo.companies().find(q).sort("name", 1)
    if limit:
        cur = cur.limit(limit)
    return list(cur)


def add_company(*, name: str, url: str, industry: str | None = None, discovered: bool = False) -> dict:
    slug = slugify(name)
    doc = {
        "slug": slug,
        "name": name,
        "industry": industry,
        "url": url,
        "discovered": discovered,
        "created_at": _now(),
    }
    return mongo.companies().find_one_and_update(
        {"slug": slug},
        {"$setOnInsert": doc, "$set": {"url": url, "industry": industry}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )


# --------------- Discovery (find new careers links) ---------------

def discover_from_url(url: str) -> list[dict]:
    """Fetch a page and persist any ATS-shaped links found as 'discovered' companies."""
    try:
        with client(timeout=20) as c:
            r = c.get(url); r.raise_for_status()
            html = r.text
    except Exception:
        return []
    added = []
    for link in discover_links(html):
        host = urlparse(link).netloc or link
        name = host.split(".")[0].title() if host else link[:40]
        doc = add_company(name=name, url=link, discovered=True)
        added.append({"name": doc["name"], "url": doc["url"]})
    return added


# --------------- Scrape one company ---------------

def _scrape_one(company: dict) -> dict:
    name, url = company["name"], company["url"]
    ats = company.get("ats")
    ats_slug = company.get("ats_slug")

    if not ats:
        hit = detect(url)
        if hit:
            ats, ats_slug = hit

    try:
        if ats and ats in REGISTRY:
            jobs = REGISTRY[ats](company, ats_slug)
            return {"company": name, "status": "ok", "ats": ats, "ats_slug": ats_slug, "jobs": jobs}
        jobs = REGISTRY["playwright"](company, url)
        return {"company": name, "status": "ok-fallback", "ats": "playwright", "ats_slug": url, "jobs": jobs}
    except ScrapeError as e:
        return {"company": name, "status": f"error:{e}"[:200], "ats": ats, "ats_slug": ats_slug, "jobs": []}
    except Exception as e:
        return {"company": name, "status": f"error:{type(e).__name__}:{e}"[:200], "ats": ats, "ats_slug": ats_slug, "jobs": []}


# --------------- Upsert ---------------

def _upsert_jobs(scraped: list[dict]) -> tuple[int, int]:
    """Returns (new, seen). Dedup by apply_url (unique index)."""
    if not scraped:
        return 0, 0
    col = mongo.jobs()
    new = seen = 0
    now = _now()
    for j in scraped:
        apply_url = (j.get("apply_url") or "").strip()
        if not apply_url or not j.get("title"):
            continue
        seen += 1
        kws = extract_keywords(j.get("title"), j.get("description"))
        doc_set = {
            "company_slug": j["company_slug"],
            "company": j["company"],
            "external_id": j.get("external_id"),
            "title": j["title"],
            "location": j.get("location"),
            "department": j.get("department"),
            "apply_url": apply_url,
            "description": (j.get("description") or "")[:12000],
            "source_ats": j.get("source_ats"),
            "posted_at": j.get("posted_at"),
            "keywords": kws,
            "last_seen": now,
        }
        try:
            res = col.update_one(
                {"apply_url": apply_url},
                {"$set": doc_set, "$setOnInsert": {"first_seen": now}},
                upsert=True,
            )
            if res.upserted_id is not None:
                new += 1
        except Exception:
            continue
    return new, seen


# --------------- Top-level run ---------------

def run_scrape(*, industry: str | None = None, limit: int | None = None, workers: int | None = None) -> dict:
    settings = get_settings()
    workers = workers or settings.scrape_workers
    seed_companies_if_empty()
    targets = list_companies(industry=industry, limit=limit)
    started = time.time()
    total_new = total_seen = total_err = 0

    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(_scrape_one, c): c for c in targets}
        for fut in cf.as_completed(futures):
            c = futures[fut]
            res = fut.result()
            status = res["status"]
            if status.startswith("error"):
                total_err += 1
            new, seen = _upsert_jobs(res["jobs"])
            total_new += new
            total_seen += seen
            mongo.companies().update_one(
                {"slug": c["slug"]},
                {"$set": {
                    "ats": res.get("ats"),
                    "ats_slug": res.get("ats_slug"),
                    "last_scraped": _now(),
                    "last_status": status,
                    "last_job_count": len(res["jobs"]),
                }},
            )

    summary = {
        "companies": len(targets),
        "jobs_new": total_new,
        "jobs_seen": total_seen,
        "errors": total_err,
        "duration_seconds": round(time.time() - started, 1),
    }
    mongo.runs().insert_one({**summary, "started_at": datetime.fromtimestamp(started, tz=timezone.utc), "finished_at": _now()})
    return summary


def scrape_single_url(url: str, name: str | None = None) -> dict:
    """Ad-hoc scrape — also persists the careers URL as a company for next time."""
    display = name or urlparse(url).netloc or url
    company = add_company(name=display, url=url, discovered=True)
    res = _scrape_one(company)
    new, seen = _upsert_jobs(res["jobs"])
    mongo.companies().update_one(
        {"slug": company["slug"]},
        {"$set": {
            "ats": res.get("ats"), "ats_slug": res.get("ats_slug"),
            "last_scraped": _now(), "last_status": res["status"],
            "last_job_count": len(res["jobs"]),
        }},
    )
    return {"company": display, "ats": res.get("ats"), "jobs_new": new, "jobs_seen": seen, "status": res["status"]}
