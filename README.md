# RoleRadar

A small backend for collecting and searching job listings. Repeated imports are safe because the database enforces a unique (source, external_id) pair, even when multiple clients try to insert the same listing.

Built with FastAPI, SQLAlchemy and SQLite.

## Run locally

Python 3.10+ and SQLite 3.35+.

```sh
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the interactive API documentation.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Database health check |
| POST | /jobs | Create a listing; duplicate returns 409 |
| GET | /jobs | Search by keyword, company and location; limit and offset |
| GET | /jobs/count | Count matching listings before pagination |
| POST | /collect | Import a batch from Remotive |

```sh
curl -X POST "http://127.0.0.1:8000/collect?limit=10"
curl "http://127.0.0.1:8000/jobs?search=engineer&location=remote&limit=20"
curl "http://127.0.0.1:8000/jobs/count?company=acme"
```

For a manual listing, send JSON to POST /jobs with source, external_id, company, title, location and url.

The importer reports added, skipped (duplicates) and invalid (malformed records). Upstream errors return HTTP 502 without committing a batch. Existing records are not overwritten. Results are ordered by descending local ID; filters are combined with AND, and keyword search matches title or company.

## Periodic collection

Run the collector directly without starting the API:

```sh
python -m app.collector --limit 10
```

A system scheduler such as cron or Windows Task Scheduler can invoke that command periodically. Use the same working directory or an absolute SQLite DATABASE_URL for both processes. No scheduler is installed automatically. Listings link back to their source, [Remotive](https://remotive.com/); follow its API usage rules.

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests use isolated SQLite databases and stubbed upstream responses, including concurrent duplicate submissions and persistence after reopening the database. They do not depend on live job availability.

## Scope

A local portfolio project, not a hosted job board. There is no user authentication, background worker service or production migration system. SQLite is the supported database. Search uses escaped substring filters rather than a full-text index. Stored timestamps are UTC; offset pagination can shift during concurrent inserts.

This version reconstructs the original RoleRadar project with AI assistance.
