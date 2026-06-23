"""Workable (jobs.workable.com / apply.workable.com)."""
from __future__ import annotations
from .base import client, get_json, post_json, ScrapeError


def fetch(company: dict, ats_slug: str) -> list[dict]:
    out = []
    with client() as c:
        # v3 endpoint, POST with cursor pagination
        url = f"https://apply.workable.com/api/v3/accounts/{ats_slug}/jobs"
        token = None
        while True:
            body = {"query": "", "location": [], "department": [], "workplace": [], "remote": []}
            if token:
                body["token"] = token
            try:
                data = post_json(c, url, body)
            except Exception as e:
                if not out:
                    raise ScrapeError(f"workable {ats_slug}: {e}")
                break
            for j in data.get("results", []):
                loc = j.get("location") or {}
                loc_str = ", ".join(filter(None, [loc.get("city"), loc.get("region"), loc.get("country")]))
                shortcode = j.get("shortcode")
                out.append({
                    "company_slug": company["slug"],
                    "company": company["name"],
                    "external_id": str(shortcode or j.get("id")),
                    "title": j.get("title", "").strip(),
                    "location": loc_str or (j.get("locations") and ", ".join(l.get("city","") for l in j["locations"])),
                    "department": j.get("department"),
                    "apply_url": f"https://apply.workable.com/{ats_slug}/j/{shortcode}/" if shortcode else None,
                    "description": j.get("description") or "",
                    "source_ats": "workable",
                    "posted_at": j.get("published_on"),
                    "raw": {},
                })
            token = data.get("nextPage")
            if not token:
                break
    return [j for j in out if j["apply_url"]]
