# pwhl-tracker

A PWHL scores, schedule, stats and standings site, modelled on mlb.com.

- [`backend/`](backend/): Python ingestion + API (FastAPI + SQLite). See its README.
- [`frontend/`](frontend/): SvelteKit SPA styled after mlb.com (News, Scores, Schedule, Stats, Standings, plus game and player pages). See its README.

Data comes from the HockeyTech/LeagueStat feed that powers thepwhl.com. This is a
non-commercial fan project.
