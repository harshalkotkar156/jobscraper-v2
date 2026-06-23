"""Recruitee: https://{slug}.recruitee.com/api/offers/"""
from __future__ import annotations
from .base import client, get_json, ScrapeError


def fetch(company: dict, ats_slug: str) -> list[dict]:
    url = f"https://{ats_slug}.recruitee.com/api/offers/"
    with client() as c:
        try:
            data = get_json(c, url)
        except Exception as e:
            raise ScrapeError(f"recruitee {ats_slug}: {e}")
    out = []
    for j in data.get("offers", []):
        out.append({
            "company_slug": company["slug"],
            "company": company["name"],
            "external_id": str(j.get("id")),
            "title": j.get("title", "").strip(),
            "location": j.get("location") or j.get("city"),
            "department": j.get("department"),
            "apply_url": j.get("careers_apply_url") or j.get("careers_url"),
            "description": (j.get("description") or "").replace("<", " <"),
            "source_ats": "recruitee",
            "posted_at": j.get("published_at"),
            "raw": {},
        })
    return out
