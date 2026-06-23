"""Ashby: https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"""
from __future__ import annotations
from .base import client, get_json, ScrapeError


def fetch(company: dict, ats_slug: str) -> list[dict]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{ats_slug}?includeCompensation=true"
    with client() as c:
        try:
            data = get_json(c, url)
        except Exception as e:
            raise ScrapeError(f"ashby {ats_slug}: {e}")
    out = []
    for j in data.get("jobs", []):
        out.append({
            "company_slug": company["slug"],
            "company": company["name"],
            "external_id": str(j.get("id")),
            "title": (j.get("title") or "").strip(),
            "location": j.get("location") or j.get("locationName"),
            "department": j.get("department") or j.get("departmentName") or j.get("team"),
            "apply_url": j.get("jobUrl") or j.get("applyUrl"),
            "description": j.get("descriptionPlain") or "",
            "source_ats": "ashby",
            "posted_at": j.get("publishedAt"),
            "raw": {"employmentType": j.get("employmentType")},
        })
    return out
