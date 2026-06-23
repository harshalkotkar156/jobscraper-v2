"""ATS detection (copied from original project, kept self-contained).
Plus a helper to *discover* a new careers/ATS URL from any company URL.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse
from ..scrapers.base import client

PATTERNS = [
    ("greenhouse", re.compile(r"boards\.greenhouse\.io/(?:embed/job_board\?for=)?([a-zA-Z0-9_\-]+)"), 1),
    ("greenhouse", re.compile(r"job-boards\.greenhouse\.io/([a-zA-Z0-9_\-]+)"), 1),
    ("greenhouse", re.compile(r"boards-api\.greenhouse\.io/v1/boards/([a-zA-Z0-9_\-]+)"), 1),
    ("lever",      re.compile(r"jobs\.lever\.co/([a-zA-Z0-9_\-]+)"), 1),
    ("lever",      re.compile(r"api\.lever\.co/v0/postings/([a-zA-Z0-9_\-]+)"), 1),
    ("ashby",      re.compile(r"jobs\.ashbyhq\.com/([a-zA-Z0-9_\-\.]+)"), 1),
    ("smartrecruiters", re.compile(r"smartrecruiters\.com/(?:sr-jobs/)?([a-zA-Z0-9_\-]+)"), 1),
    ("smartrecruiters", re.compile(r"careers\.smartrecruiters\.com/([a-zA-Z0-9_\-]+)"), 1),
    ("workable",   re.compile(r"apply\.workable\.com/([a-zA-Z0-9_\-]+)"), 1),
    ("workable",   re.compile(r"jobs\.workable\.com/([a-zA-Z0-9_\-]+)"), 1),
    ("recruitee",  re.compile(r"([a-zA-Z0-9_\-]+)\.recruitee\.com"), 1),
    ("personio",   re.compile(r"([a-zA-Z0-9_\-]+)\.jobs\.personio\.(?:com|de)"), 1),
    ("teamtailor", re.compile(r"([a-zA-Z0-9_\-]+)\.teamtailor\.com"), 1),
    ("workday",    re.compile(r"(https?://[a-z0-9\-]+\.myworkdayjobs\.com/[^\s\"'<>]+)"), 1),
    ("workday",    re.compile(r"(https?://[a-z0-9\-]+\.wd\d+\.myworkdayjobs\.com/[^\s\"'<>]+)"), 1),
]


def _match(text: str) -> tuple[str, str] | None:
    for ats, rx, grp in PATTERNS:
        m = rx.search(text)
        if m:
            return ats, m.group(grp)
    return None


def detect(url: str) -> tuple[str, str] | None:
    """Return (ats, ats_slug) if detectable; otherwise None."""
    hit = _match(url)
    if hit:
        return hit
    try:
        with client(timeout=20) as c:
            r = c.get(url)
            r.raise_for_status()
            html = r.text
    except Exception:
        return None
    return _match(html)


def discover_links(html: str) -> list[str]:
    """Pull any ATS-shaped URLs out of an HTML blob, for new-careers discovery."""
    found: set[str] = set()
    for ats, rx, _grp in PATTERNS:
        for m in rx.finditer(html):
            found.add(m.group(0) if ats == "workday" else m.group(0))
    return sorted(found)
