"""Scrape control endpoints. Runs scrapes in a background thread so the API
stays responsive — status is exposed via /api/scrape/status."""
from __future__ import annotations

import threading
import time
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from ..db import mongo
from ..services import pipeline

router = APIRouter(prefix="/api/scrape", tags=["scrape"])

_state = {
    "running": False,
    "started_at": None,
    "finished_at": None,
    "message": "idle",
    "summary": None,
    "log": [],
}
_lock = threading.Lock()


def _log(msg: str):
    with _lock:
        _state["log"].append(f"[{time.strftime('%H:%M:%S')}] {msg}")
        _state["log"] = _state["log"][-300:]


def _run(industry, limit, workers):
    try:
        with _lock:
            _state["running"] = True
            _state["started_at"] = int(time.time())
            _state["finished_at"] = None
            _state["message"] = "scraping…"
            _state["summary"] = None
            _state["log"] = []
        _log(f"Starting scrape industry={industry} limit={limit} workers={workers}")
        summary = pipeline.run_scrape(industry=industry, limit=limit, workers=workers)
        _log(f"Done: new={summary['jobs_new']} seen={summary['jobs_seen']} errors={summary['errors']}")
        with _lock:
            _state["summary"] = summary
            _state["message"] = "done"
    except Exception as e:
        _log(f"FATAL: {type(e).__name__}: {e}")
        with _lock:
            _state["message"] = f"error: {e}"
    finally:
        with _lock:
            _state["running"] = False
            _state["finished_at"] = int(time.time())


class ScrapeIn(BaseModel):
    industry: Optional[str] = None
    limit: Optional[int] = None
    workers: Optional[int] = None


@router.post("")
def start_scrape(body: ScrapeIn):
    with _lock:
        if _state["running"]:
            return {"ok": False, "error": "already running"}
    t = threading.Thread(target=_run, args=(body.industry, body.limit, body.workers), daemon=True)
    t.start()
    return {"ok": True, "started": True}


class ScrapeUrlIn(BaseModel):
    url: str
    name: Optional[str] = None


@router.post("/url")
def scrape_url(body: ScrapeUrlIn):
    """Scrape one careers URL synchronously and persist it for next time."""
    return pipeline.scrape_single_url(body.url, body.name)


@router.get("/status")
def status():
    with _lock:
        return dict(_state)


@router.get("/stats")
def stats():
    db = mongo.get_db()
    jobs = db["jobs"].estimated_document_count()
    comps = db["companies"].estimated_document_count()
    with_jobs = len(list(db["jobs"].aggregate([{"$group": {"_id": "$company_slug"}}])))
    runs = db["runs"].estimated_document_count()
    by_ats = list(db["jobs"].aggregate([
        {"$group": {"_id": "$source_ats", "n": {"$sum": 1}}},
        {"$sort": {"n": -1}},
    ]))
    return {
        "jobs": jobs,
        "companies": comps,
        "companies_with_jobs": with_jobs,
        "runs": runs,
        "by_ats": [{"ats": x["_id"] or "-", "jobs": x["n"]} for x in by_ats],
    }
