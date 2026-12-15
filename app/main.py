from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import collector, repository
from app.db import Base, engine, get_db
from app.models import Job
from app.schemas import ImportReport, JobCreate, JobRead


@asynccontextmanager
async def lifespan(_app):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title='RoleRadar', version='1.0.0', lifespan=lifespan)
DB = Annotated[Session, Depends(get_db)]
Filter = Annotated[str | None, Query(max_length=200)]


@app.get('/health')
def health(db: DB):
    db.execute(text('SELECT 1'))
    return {'status': 'ok'}


@app.post('/jobs', response_model=JobRead, status_code=201)
def create_job(job: JobCreate, db: DB):
    job_id = repository.insert_job(db, job)
    if job_id is None:
        db.rollback()
        raise HTTPException(409, 'Job already exists')
    db.commit()
    return db.get(Job, job_id)


@app.get('/jobs', response_model=list[JobRead])
def get_jobs(db: DB, search: Filter = None, location: Filter = None,
             company: Filter = None, limit: Annotated[int, Query(ge=1, le=100)] = 50,
             offset: Annotated[int, Query(ge=0)] = 0):
    return repository.list_jobs(db, search, location, company, limit, offset)


@app.get('/jobs/count')
def get_count(db: DB, search: Filter = None, location: Filter = None, company: Filter = None):
    return {'count': repository.count_jobs(db, search, location, company)}


@app.post('/collect', response_model=ImportReport)
def collect(db: DB, limit: Annotated[int, Query(ge=1, le=100)] = 10):
    try:
        return collector.import_jobs(db, limit)
    except collector.UpstreamError as exc:
        raise HTTPException(502, str(exc)) from exc
