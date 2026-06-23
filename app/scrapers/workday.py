"""Workday: CXS jobs POST API. Slug is a tuple (tenant, site) parsed from the careers URL,
e.g. https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite -> ('nvidia', 'NVIDIAExternalCareerSite')
With the wd subdomain inferred from the host.
"""
from __future__ import annotations

from urllib.parse import urlparse
from .base import client, post_json, ScrapeError


def _parse_url(url: str):
    p = urlparse(url)
    host = p.netloc  # nvidia.wd5.myworkdayjobs.com
    parts = host.split(".")
    if len(parts) < 4 or "myworkdayjobs" not in host:
        raise ScrapeError(f"not a workday url: {url}")
    tenant = parts[0]
    wd = parts[1]  # wd5
    # path: /en-US/SITE or /SITE
    segs = [s for s in p.path.split("/") if s]
    site = segs[-1] if segs else None
    if not site:
        raise ScrapeError(f"workday site not in url: {url}")
    return tenant, wd, site


def fetch(company: dict, ats_slug: str | None) -> list[dict]:
    # ats_slug is the full careers URL for workday
    url = ats_slug or company["url"]
    tenant, wd, site = _parse_url(url)
    api = f"https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
    out = []
    offset, limit = 0, 20
    with client() as c:
        while True:
            try:
                data = post_json(c, api, {"appliedFacets": {}, "limit": limit, "offset": offset, "searchText": ""})
            except Exception as e:
                if offset == 0:
                    raise ScrapeError(f"workday {tenant}/{site}: {e}")
                break
            postings = data.get("jobPostings", [])
            if not postings:
                break
            for j in postings:
                ext_path = j.get("externalPath") or ""
                apply_url = f"https://{tenant}.{wd}.myworkdayjobs.com/en-US/{site}{ext_path}" if ext_path else None
                out.append({
                    "company_slug": company["slug"],
                    "company": company["name"],
                    "external_id": j.get("bulletFields", [None])[0] or ext_path or j.get("title"),
                    "title": (j.get("title") or "").strip(),
                    "location": j.get("locationsText"),
                    "department": None,
                    "apply_url": apply_url,
                    "description": "",
                    "source_ats": "workday",
                    "posted_at": j.get("postedOn"),
                    "raw": {},
                })
            total = data.get("total") or len(postings)
            offset += limit
            if offset >= total or len(postings) < limit:
                break
    return [j for j in out if j["apply_url"]]
