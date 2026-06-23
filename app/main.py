"""FastAPI entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from .api import admin, companies, imports, jobs, scrape
from .db import mongo
from .services import cleanup, pipeline

log = logging.getLogger("jobscraper")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

_scheduler: BackgroundScheduler | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Touch the DB to build indexes (incl. TTL) at boot
    mongo.get_db()
    inserted = pipeline.seed_companies_if_empty()
    if inserted:
        log.info("Seeded %d companies from seed/companies.json", inserted)

    global _scheduler
    _scheduler = BackgroundScheduler(daemon=True)
    # Daily belt-and-braces cleanup; the Mongo TTL index also removes expired jobs.
    _scheduler.add_job(cleanup.cleanup_old_jobs, "interval", hours=24, id="daily_cleanup", replace_existing=True)
    _scheduler.start()
    log.info("Scheduler started")
    try:
        yield
    finally:
        if _scheduler:
            _scheduler.shutdown(wait=False)


app = FastAPI(title="JobScraper Microservice", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jobs.router)
app.include_router(companies.router)
app.include_router(scrape.router)
app.include_router(imports.router)
app.include_router(admin.router)


UI_DIR = Path(__file__).resolve().parent / "ui"


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(UI_DIR / "index.html")


@app.get("/health")
def health():
    return {"sucesss": True, "message" : "server is working"}
