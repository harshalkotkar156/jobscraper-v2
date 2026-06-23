"""Greenhouse: https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"""
from __future__ import annotations

from selectolax.parser import HTMLParser
from .base import client, get_json, ScrapeError


def fetch(company: dict, ats_slug: str) -> list[dict]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{ats_slug}/jobs?content=true"
    with client() as c:
        try:
            data = get_json(c, url)
        except Exception as e:
            raise ScrapeError(f"greenhouse api {ats_slug}: {e}")
    out = []
    for j in data.get("jobs", []):
        desc = j.get("content") or ""
        # Greenhouse returns HTML-encoded content; selectolax cleans it
        try:
            desc = HTMLParser(desc).text(separator=" ", strip=True)
        except Exception:
            pass
        loc = (j.get("location") or {}).get("name")
        offices = ", ".join(o.get("name", "") for o in (j.get("offices") or []) if o.get("name"))
        out.append({
            "company_slug": company["slug"],
            "company": company["name"],
            "external_id": str(j["id"]),
            "title": j.get("title", "").strip(),
            "location": loc or offices or None,
            "department": ", ".join(d.get("name", "") for d in (j.get("departments") or []) if d.get("name")) or None,
            "apply_url": j.get("absolute_url"),
            "description": desc,
            "source_ats": "greenhouse",
            "posted_at": j.get("updated_at"),
            "raw": {"id": j.get("id"), "location": loc},
        })
    return out
