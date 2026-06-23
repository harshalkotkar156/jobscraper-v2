"""Excel/CSV careers-page import.

Reads a spreadsheet, picks the column that looks like a URL (or named 'url' /
'careers' / 'link' / 'website'), and optional 'name' / 'company' / 'industry'
columns. Each row becomes a Company in Mongo (deduped by slug + URL).
"""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from urllib.parse import urlparse

from openpyxl import load_workbook

from . import pipeline

URL_HEADERS = {"url", "careers", "careers_url", "career_url", "career page",
               "careers page", "careers_link", "link", "website", "site"}
NAME_HEADERS = {"name", "company", "company_name", "organisation", "organization"}
INDUSTRY_HEADERS = {"industry", "sector", "vertical", "category"}

URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def _rows_from_xlsx(data: bytes) -> list[dict]:
    wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    headers = [_norm(str(h) if h is not None else "") for h in rows[0]]
    return _rows_from_table(headers, rows[1:])


def _rows_from_csv(data: bytes) -> list[dict]:
    text = data.decode("utf-8-sig", errors="replace")
    reader = list(csv.reader(io.StringIO(text)))
    if not reader:
        return []
    headers = [_norm(h) for h in reader[0]]
    return _rows_from_table(headers, reader[1:])


def _rows_from_table(headers: list[str], rows: list) -> list[dict]:
    # Map header → column index (best effort)
    url_idx = next((i for i, h in enumerate(headers) if h in URL_HEADERS), None)
    name_idx = next((i for i, h in enumerate(headers) if h in NAME_HEADERS), None)
    ind_idx = next((i for i, h in enumerate(headers) if h in INDUSTRY_HEADERS), None)

    # Fallback: scan each cell for any URL
    def find_url(row):
        if url_idx is not None and url_idx < len(row) and row[url_idx]:
            return str(row[url_idx]).strip()
        for cell in row:
            if not cell:
                continue
            m = URL_RE.search(str(cell))
            if m:
                return m.group(0)
        return None

    out = []
    for row in rows:
        if not row:
            continue
        url = find_url(row)
        if not url:
            continue
        url = url.split()[0]
        name = None
        if name_idx is not None and name_idx < len(row) and row[name_idx]:
            name = str(row[name_idx]).strip()
        if not name:
            name = (urlparse(url).netloc or url).split(":")[0]
        industry = None
        if ind_idx is not None and ind_idx < len(row) and row[ind_idx]:
            industry = str(row[ind_idx]).strip()
        out.append({"name": name, "url": url, "industry": industry})
    return out


def import_bytes(data: bytes, filename: str) -> dict:
    name = (filename or "").lower()
    if name.endswith(".csv"):
        rows = _rows_from_csv(data)
    else:
        rows = _rows_from_xlsx(data)
    added = updated = 0
    for r in rows:
        before = pipeline.mongo.companies().find_one({"slug": pipeline.slugify(r["name"])})
        pipeline.add_company(name=r["name"], url=r["url"], industry=r.get("industry"))
        if before:
            updated += 1
        else:
            added += 1
    return {"parsed": len(rows), "added": added, "updated": updated}
