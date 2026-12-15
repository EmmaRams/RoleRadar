from datetime import datetime, timezone

from sqlalchemy import DateTime, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Job(Base):
    __tablename__ = 'jobs'
    __table_args__ = (UniqueConstraint('source', 'external_id', name='uq_job_source_id'),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(50))
    external_id: Mapped[str] = mapped_column(String(100))
    company: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(250))
    location: Mapped[str] = mapped_column(String(250))
    url: Mapped[str] = mapped_column(String(2048))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
