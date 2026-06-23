"""Playwright fallback for SPA careers pages with no public ATS API.

Heuristics:
 1. Open the careers URL.
 2. Repeatedly click any visible button matching /load more|show more|next|view more/i
    until none remain (capped to 20 iterations).
 3. Collect candidate "job links" — anchors whose href contains one of:
       /job, /jobs, /position, /opening, /career, /apply, /vacanc
    and whose visible text is between 4 and 120 chars.
 4. Dedupe by href; the link text becomes the title.

This is intentionally coarse — for accuracy use one of the ATS-specific scrapers.
The fallback's goal is to never return zero rows for a real careers page.
"""
from __future__ import annotations

import re
import hashlib
from urllib.parse import urljoin, urlparse


JOB_HREF_RE = re.compile(r"/(job|jobs|position|positions|opening|openings|career|careers|apply|vacanc)", re.I)
LOAD_MORE_RE = re.compile(r"\b(load more|show more|view more|see more|next|more jobs)\b", re.I)


def fetch(company: dict, ats_slug: str | None = None) -> list[dict]:
    from playwright.sync_api import sync_playwright

    url = ats_slug or company["url"]
    parsed_root = urlparse(url)
    base_origin = f"{parsed_root.scheme}://{parsed_root.netloc}"

    results: dict[str, dict] = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            user_agent=("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
            viewport={"width": 1366, "height": 900},
        )
        page = ctx.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            try:
                page.wait_for_load_state("networkidle", timeout=8000)
            except Exception:
                pass

            # Try to expand pagination / load-more
            for _ in range(20):
                clicked = False
                buttons = page.query_selector_all("button, a")
                for b in buttons:
                    try:
                        txt = (b.inner_text() or "").strip()
                    except Exception:
                        continue
                    if txt and LOAD_MORE_RE.search(txt) and b.is_visible():
                        try:
                            b.click(timeout=2000)
                            page.wait_for_timeout(800)
                            clicked = True
                            break
                        except Exception:
                            continue
                if not clicked:
                    break

            # Scroll to bottom a few times to trigger lazy loaders
            for _ in range(6):
                page.mouse.wheel(0, 4000)
                page.wait_for_timeout(400)

            anchors = page.query_selector_all("a[href]")
            for a in anchors:
                try:
                    href = a.get_attribute("href") or ""
                    text = (a.inner_text() or "").strip()
                except Exception:
                    continue
                if not href or not text:
                    continue
                if len(text) < 4 or len(text) > 120:
                    continue
                if not JOB_HREF_RE.search(href):
                    continue
                abs_url = urljoin(url, href)
                # Skip nav/page-section anchors
                if abs_url == url or abs_url.endswith("#"):
                    continue
                results.setdefault(abs_url, {"title": text, "href": abs_url})
        finally:
            ctx.close()
            browser.close()

    out = []
    for href, item in results.items():
        ext_id = hashlib.sha1(href.encode()).hexdigest()[:16]
        out.append({
            "company_slug": company["slug"],
            "company": company["name"],
            "external_id": ext_id,
            "title": item["title"],
            "location": None,
            "department": None,
            "apply_url": href,
            "description": "",
            "source_ats": "playwright",
            "posted_at": None,
            "raw": {"origin": base_origin},
        })
    return out
