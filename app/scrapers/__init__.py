from . import greenhouse, lever, ashby, smartrecruiters, workable, recruitee, personio, teamtailor, workday, playwright_fallback

REGISTRY = {
    "greenhouse": greenhouse.fetch,
    "lever": lever.fetch,
    "ashby": ashby.fetch,
    "smartrecruiters": smartrecruiters.fetch,
    "workable": workable.fetch,
    "recruitee": recruitee.fetch,
    "personio": personio.fetch,
    "teamtailor": teamtailor.fetch,
    "workday": workday.fetch,
    "playwright": playwright_fallback.fetch,
}
