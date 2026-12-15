import argparse
import json

import httpx
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.repository import insert_job
from app.schemas import JobCreate

REMOTIVE_URL = 'https://remotive.com/api/remote-jobs'


class UpstreamError(Exception):
    pass


def fetch_jobs(limit):
    try:
        response = httpx.get(REMOTIVE_URL, params={'limit': limit}, timeout=15)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or not isinstance(payload.get('jobs'), list):
            raise ValueError('missing jobs list')
        return payload['jobs'][:limit]
    except (httpx.HTTPError, ValueError) as exc:
        raise UpstreamError('Remotive request failed or returned invalid data') from exc


def parse_job(row):
    if not isinstance(row, dict) or type(row.get('id')) not in (int, str):
        raise ValueError('missing job ID')
    return JobCreate(source='remotive', external_id=str(row['id']),
                     company=row.get('company_name'), title=row.get('title'),
                     location=row.get('candidate_required_location') or 'Unspecified',
                     url=row.get('url'))


def import_jobs(db: Session, limit=10):
    if not 1 <= limit <= 100:
        raise ValueError('limit must be between 1 and 100')
    rows = fetch_jobs(limit)
    report = dict(added=0, skipped=0, invalid=0)
    try:
        for row in rows:
            try:
                job = parse_job(row)
            except (ValidationError, ValueError):
                report['invalid'] += 1
                continue
            key = 'added' if insert_job(db, job) is not None else 'skipped'
            report[key] += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return report


def main():
    from app.db import Base, SessionLocal, engine

    parser = argparse.ArgumentParser(description='Import a batch from Remotive')
    parser.add_argument('--limit', type=int, choices=range(1, 101), default=10)
    args = parser.parse_args()
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        try:
            print(json.dumps(import_jobs(db, args.limit)))
        except UpstreamError as exc:
            parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
