# JobScraper — FastAPI + MongoDB microservice

ATS-first job scraper (Greenhouse, Lever, Ashby, SmartRecruiters, Workable,
Recruitee, Personio, Teamtailor, Workday) with a Playwright fallback for
custom careers pages. Stores everything in **MongoDB**, exposes a clean
**FastAPI** for downstream apps, ships a small built-in UI, and auto-removes
jobs older than 30 days.

## Features

- Scrapes only real job postings (with apply URLs) — careers-page URLs are
  kept in their own collection.
- Stores results in **MongoDB**; connection string comes from a single env
  variable (`MONGODB_URI`).
- Deduplicates jobs by **apply URL** (unique Mongo index).
- Extracts **keywords** from each job's title + description and stores them
  on the job document.
- `/api/jobs/search?keywords=python,aws` for keyword filtering (AND or OR).
- **Auto-discovery**: while scraping/importing, any ATS-shaped link found on
  a careers page is stored as a new careers entry for next time.
- **Excel/CSV import** for bulk-loading careers URLs.
- **30-day TTL**: Mongo deletes jobs older than `JOB_TTL_DAYS` automatically
  (a daily APScheduler job also runs as a belt-and-braces sweep). Companies
  are never deleted.

## Project layout

```
jobscraper/
├── app/
│   ├── main.py                 # FastAPI app + lifespan + scheduler
│   ├── config.py               # env settings (pydantic-settings)
│   ├── db/mongo.py             # Mongo client + indexes (incl. TTL + text)
│   ├── scrapers/               # ATS-specific scrapers (unchanged from v0)
│   ├── services/
│   │   ├── detect.py           # ATS detection + link discovery
│   │   ├── pipeline.py         # load → scrape → upsert
│   │   ├── keywords.py         # keyword extractor (dict + heuristics)
│   │   ├── importer.py         # xlsx/csv careers-page import
│   │   └── cleanup.py          # manual sweep (TTL does the real work)
│   ├── api/
│   │   ├── jobs.py             # GET /api/jobs, /api/jobs/search
│   │   ├── companies.py        # GET/POST /api/companies + /discover
│   │   ├── scrape.py           # scrape control + status + stats
│   │   ├── imports.py          # POST /api/import/careers (file upload)
│   │   └── admin.py            # POST /api/admin/cleanup
│   ├── ui/index.html           # built-in dashboard (tabs: Jobs/Companies/Scrape/Import)
│   └── seed/companies.json     # ~226 companies (auto-seeded on first run)
├── run.py                      # uvicorn entrypoint
├── requirements.txt
└── .env.example
```

## Setup

```bash
cd jobscraper
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium     # only needed for the fallback

cp .env.example .env
# edit .env and set MONGODB_URI=mongodb+srv://… or mongodb://localhost:27017
```

## Run

```bash
python run.py        # → http://localhost:8000  (UI + API)
```

Open <http://localhost:8000>. First boot seeds ~226 companies into Mongo.
Hit **Start scrape** on the Scrape tab (or `POST /api/scrape`).

## API

### Jobs
- `GET  /api/jobs?q=&keywords=&any_keyword=&company=&ats=&location=&limit=&skip=`
- `GET  /api/jobs/search?keywords=python,aws&mode=all|any`
- `GET  /api/jobs/{apply_url}` — full record (incl. description)

### Careers pages / companies
- `GET  /api/companies?industry=&discovered=true|false`
- `POST /api/companies`  body `{name, url, industry?}`
- `POST /api/companies/discover?url=…` — scans page for ATS links

### Scraping
- `POST /api/scrape` body `{industry?, limit?, workers?}` (background)
- `POST /api/scrape/url` body `{url, name?}` (synchronous, also persists URL)
- `GET  /api/scrape/status`
- `GET  /api/scrape/stats`

### Import
- `POST /api/import/careers`  multipart file (`.xlsx`, `.xls`, `.csv`)

### Admin
- `POST /api/admin/cleanup?days=30` — force-delete jobs older than `days`

Full interactive docs at `/docs`.

## Mongo collections

- `companies` — `slug` (unique), `name`, `url` (unique), `industry`,
  `ats`, `ats_slug`, `discovered`, `last_scraped`, `last_status`, …
- `jobs` — `apply_url` (unique), `company`, `company_slug`, `title`,
  `description`, `location`, `department`, `source_ats`, `keywords[]`,
  `first_seen`, `last_seen` (TTL field), `posted_at`.
- `runs` — one document per scrape run with summary counters.

## How dedup, TTL & keywords work

- **Dedup**: `apply_url` has a unique index. Re-scrapes update the existing
  document and bump `last_seen` (so jobs that are still posted never expire).
- **TTL**: `last_seen` has `expireAfterSeconds = JOB_TTL_DAYS * 86400`.
  Mongo removes documents in the background every ~60s. Companies are not
  affected.
- **Keywords**: extracted by `app/services/keywords.py` from title + description
  using a curated tech dictionary + capitalised-phrase heuristics. Stored in
  `jobs.keywords` and indexed for fast `$all` / `$in` queries.

## Changing the TTL

Edit `JOB_TTL_DAYS` in `.env`, then either restart the service **or** call
`mongo.reset_ttl_index()` once (the index has to be recreated for the new
duration to take effect).
