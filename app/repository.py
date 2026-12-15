from sqlalchemy import func, or_, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.models import Job
from app.schemas import JobCreate


def insert_job(db: Session, job: JobCreate) -> int | None:
    values = job.model_dump(mode='json')
    # The database, not a read-before-write check, arbitrates competing imports.
    stmt = insert(Job).values(**values).on_conflict_do_nothing(
        index_elements=['source', 'external_id']
    ).returning(Job.id)
    return db.execute(stmt).scalar_one_or_none()


def conditions(search=None, location=None, company=None):
    filters = []
    if search and search.strip():
        value = search.strip()
        filters.append(or_(Job.title.icontains(value, autoescape=True),
                           Job.company.icontains(value, autoescape=True)))
    if location and location.strip():
        filters.append(Job.location.icontains(location.strip(), autoescape=True))
    if company and company.strip():
        filters.append(Job.company.icontains(company.strip(), autoescape=True))
    return filters


def list_jobs(db, search=None, location=None, company=None, limit=50, offset=0):
    stmt = select(Job).where(*conditions(search, location, company))
    return db.scalars(stmt.order_by(Job.id.desc()).offset(offset).limit(limit)).all()


def count_jobs(db, search=None, location=None, company=None):
    stmt = select(func.count()).select_from(Job).where(*conditions(search, location, company))
    return db.scalar(stmt)
