"""SmartRecruiters: https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset=…"""
from __future__ import annotations
from .base import client, get_json, ScrapeError


def fetch(company: dict, ats_slug: str) -> list[dict]:
    out = []
    offset, limit = 0, 100
    with client() as c:
        while True:
            url = f"https://api.smartrecruiters.com/v1/companies/{ats_slug}/postings?limit={limit}&offset={offset}"
            try:
                data = get_json(c, url)
            except Exception as e:
                if offset == 0:
                    raise ScrapeError(f"smartrecruiters {ats_slug}: {e}")
                break
            content = data.get("content", [])
            if not content:
                break
            for j in content:
                loc = j.get("location") or {}
                loc_str = ", ".join(filter(None, [loc.get("city"), loc.get("region"), loc.get("country")]))
                dept = (j.get("department") or {}).get("label")
                ref = j.get("refNumber") or j.get("id")
                apply_url = f"https://jobs.smartrecruiters.com/{ats_slug}/{ref}"
                out.append({
                    "company_slug": company["slug"],
                    "company": company["name"],
                    "external_id": str(j.get("id") or ref),
                    "title": j.get("name", "").strip(),
                    "location": loc_str or None,
                    "department": dept,
                    "apply_url": apply_url,
                    "description": "",
                    "source_ats": "smartrecruiters",
                    "posted_at": j.get("releasedDate") or j.get("postingUrl"),
                    "raw": {},
                })
            if len(content) < limit:
                break
            offset += limit
    return out
