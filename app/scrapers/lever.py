"""Lever: https://api.lever.co/v0/postings/{slug}?mode=json"""
from __future__ import annotations

from selectolax.parser import HTMLParser
from .base import client, get_json, ScrapeError


def fetch(company: dict, ats_slug: str) -> list[dict]:
    url = f"https://api.lever.co/v0/postings/{ats_slug}?mode=json"
    with client() as c:
        try:
            data = get_json(c, url)
        except Exception as e:
            raise ScrapeError(f"lever {ats_slug}: {e}")
    out = []
    for j in data:
        desc = j.get("descriptionPlain") or ""
        if not desc and j.get("description"):
            try:
                desc = HTMLParser(j["description"]).text(separator=" ", strip=True)
            except Exception:
                desc = j["description"]
        cats = j.get("categories") or {}
        out.append({
            "company_slug": company["slug"],
            "company": company["name"],
            "external_id": str(j.get("id")),
            "title": (j.get("text") or "").strip(),
            "location": cats.get("location"),
            "department": cats.get("department") or cats.get("team"),
            "apply_url": j.get("hostedUrl") or j.get("applyUrl"),
            "description": desc,
            "source_ats": "lever",
            "posted_at": str(j.get("createdAt") or ""),
            "raw": {"commitment": cats.get("commitment")},
        })
    return out
