"""Personio: https://{slug}.jobs.personio.com/xml — but we use the JSON variant on /search.json"""
from __future__ import annotations
import httpx
from .base import client, ScrapeError


def fetch(company: dict, ats_slug: str) -> list[dict]:
    # Personio's public JSON search; not officially documented but widely used.
    url = f"https://{ats_slug}.jobs.personio.com/search.json?language=en"
    with client() as c:
        try:
            r = c.get(url)
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            raise ScrapeError(f"personio {ats_slug}: {e}")
    out = []
    for j in data:
        out.append({
            "company_slug": company["slug"],
            "company": company["name"],
            "external_id": str(j.get("id")),
            "title": (j.get("name") or "").strip(),
            "location": j.get("office"),
            "department": j.get("department"),
            "apply_url": j.get("url"),
            "description": "",
            "source_ats": "personio",
            "posted_at": j.get("createdAt"),
            "raw": {},
        })
    return out
