"""Teamtailor: https://{slug}.teamtailor.com/jobs.json"""
from __future__ import annotations
from .base import client, get_json, ScrapeError


def fetch(company: dict, ats_slug: str) -> list[dict]:
    url = f"https://{ats_slug}.teamtailor.com/jobs.json"
    out = []
    with client() as c:
        try:
            data = get_json(c, url)
        except Exception as e:
            raise ScrapeError(f"teamtailor {ats_slug}: {e}")
        jobs = data if isinstance(data, list) else data.get("jobs", [])
        for j in jobs:
            out.append({
                "company_slug": company["slug"],
                "company": company["name"],
                "external_id": str(j.get("id") or j.get("uuid")),
                "title": (j.get("title") or "").strip(),
                "location": (j.get("location") or {}).get("name") if isinstance(j.get("location"), dict) else j.get("location"),
                "department": (j.get("department") or {}).get("name") if isinstance(j.get("department"), dict) else j.get("department"),
                "apply_url": j.get("careersite-job-url") or j.get("url"),
                "description": j.get("body") or "",
                "source_ats": "teamtailor",
                "posted_at": j.get("published-at") or j.get("created-at"),
                "raw": {},
            })
    return [j for j in out if j["apply_url"]]
